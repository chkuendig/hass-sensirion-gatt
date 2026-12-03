"""Deduplicated sample archive. No HA database access; only private SQLite."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from math import gcd, isfinite
from pathlib import Path
import sqlite3


class ArchiveError(ValueError):
    """An export cannot be merged without guessing at sample identity."""


def _read_csv(path: Path):
    rows = []
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            timestamp = datetime.fromisoformat(row["timestamp_utc"])
            if timestamp.utcoffset() is None:
                raise ArchiveError("Naive sample timestamp")
            values = (float(row["temperature_c"]), float(row["humidity_pct"]), int(row["co2_ppm"]))
            if not all(isfinite(v) for v in values):
                raise ArchiveError("Non-finite sample")
            rows.append((round(timestamp.timestamp() * 1000), values))
    if not rows:
        raise ArchiveError("Empty export")
    if any(a[0] >= b[0] for a, b in zip(rows, rows[1:])):
        raise ArchiveError("Non-increasing sample timestamps")
    return rows


def _choose_offset(incoming, existing):
    """Use identical overlapping triples to validate alignment.

    Most downloads differ only in estimated clock phase. If phase drift
    crosses half an interval, permit a nearby whole-slot correction only
    with at least three matching, distinct measurements and no conflicts.
    """
    candidates = []
    for offset in range(-2, 3):
        matches = set()
        conflicts = 0
        count = 0
        for slot, values in incoming:
            old = existing.get(slot + offset)
            if old is None:
                continue
            if old == values:
                matches.add(values)
                count += 1
            else:
                conflicts += 1
        candidates.append((offset, conflicts, len(matches), count))
    baseline = candidates[2]
    nonzero = [c for c in candidates if c[0] != 0 and c[1] == 0 and c[2] >= 3]
    nonzero.sort(key=lambda c: (c[2], c[3]), reverse=True)
    if nonzero:
        best = nonzero[0]
        if (best[2], best[3]) > (baseline[2], baseline[3]) or baseline[1]:
            if len(nonzero) == 1 or best[2:] != nonzero[1][2:]:
                return best[0]
    if baseline[1]:
        raise ArchiveError("Conflicting overlapping readings; CSV retained without merging")
    return 0


class HistoryArchive:
    """Merge immutable exports onto per-interval canonical sample grids."""

    def __init__(self, folder: Path, address: str):
        self.folder = folder
        self.prefix = address.replace(":", "")
        self.path = folder / f"{self.prefix}.sqlite3"

    def _open(self):
        self.folder.mkdir(mode=0o700, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=15)
        self.path.chmod(0o600)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS anchors (
                interval_ms INTEGER PRIMARY KEY, anchor_ms INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS samples (
                interval_ms INTEGER NOT NULL, slot INTEGER NOT NULL,
                timestamp_ms INTEGER NOT NULL, observed_ms INTEGER NOT NULL,
                temperature REAL NOT NULL, humidity REAL NOT NULL, co2 INTEGER NOT NULL,
                PRIMARY KEY (interval_ms, slot)
            );
            CREATE INDEX IF NOT EXISTS samples_timestamp ON samples(timestamp_ms);
            CREATE TABLE IF NOT EXISTS imports (
                filename TEXT PRIMARY KEY, rows INTEGER NOT NULL,
                inserted INTEGER NOT NULL, duplicates INTEGER NOT NULL
            );
        """)
        return db

    def _merge(self, db, path, interval_ms=None):
        if db.execute("SELECT 1 FROM imports WHERE filename=?", (path.name,)).fetchone():
            return 0, 0
        rows = _read_csv(path)
        if interval_ms is None:
            # Existing CSVs have exact spacing but not a header with the
            # interval. Derive it from all differences (including gaps).
            if len(rows) < 2:
                raise ArchiveError("Cannot infer interval from a single legacy sample")
            interval_ms = gcd(*(b[0] - a[0] for a, b in zip(rows, rows[1:])))
        if interval_ms <= 0 or any(
            (t - rows[0][0]) % interval_ms for t, _ in rows
        ):
            raise ArchiveError("Samples do not share the declared logging interval")
        anchor_row = db.execute(
            "SELECT anchor_ms FROM anchors WHERE interval_ms=?", (interval_ms,)
        ).fetchone()
        anchor = anchor_row[0] if anchor_row else rows[0][0]
        incoming = [(round((t - anchor) / interval_ms), values) for t, values in rows]
        existing = {
            slot: (temperature, humidity, co2)
            for slot, temperature, humidity, co2 in db.execute(
                "SELECT slot,temperature,humidity,co2 FROM samples "
                "WHERE interval_ms=? AND slot BETWEEN ? AND ?",
                (interval_ms, incoming[0][0] - 2, incoming[-1][0] + 2),
            )
        }
        offset = _choose_offset(incoming, existing)
        if anchor_row is None:
            db.execute("INSERT INTO anchors VALUES (?,?)", (interval_ms, anchor))

        new = 0
        duplicates = 0
        for (observed, values), (slot, _) in zip(rows, incoming, strict=True):
            slot += offset
            if slot in existing:
                # _choose_offset has already validated matching overlaps.
                duplicates += 1
                continue
            db.execute(
                "INSERT INTO samples VALUES (?,?,?,?,?,?,?)",
                (interval_ms, slot, anchor + slot * interval_ms, observed, *values),
            )
            new += 1
        db.execute("INSERT INTO imports VALUES (?,?,?,?)",
                   (path.name, len(rows), new, duplicates))
        return new, duplicates

    def sync(self, current_file=None, interval_ms=None):
        """Import previous and new CSVs and recompute hourly statistics."""
        db = self._open()
        new = duplicates = 0
        errors = []
        try:
            for path in sorted(self.folder.glob(f"{self.prefix}_*.csv")):
                try:
                    with db:
                        n, d = self._merge(
                            db, path, interval_ms if path == current_file else None
                        )
                    new += n
                    duplicates += d
                except (ArchiveError, ValueError, KeyError, csv.Error) as err:
                    errors.append(f"{path.name}: {err}")
            count, oldest, newest = db.execute(
                "SELECT COUNT(*), MIN(timestamp_ms), MAX(timestamp_ms) FROM samples"
            ).fetchone()
            hourly = db.execute("""
                SELECT (timestamp_ms / 3600000) * 3600000 AS hour,
                    MIN(temperature), MAX(temperature), AVG(temperature),
                    MIN(humidity), MAX(humidity), AVG(humidity),
                    MIN(co2), MAX(co2), AVG(co2), COUNT(*)
                FROM samples GROUP BY hour ORDER BY hour
            """).fetchall()
            def iso(ts):
                return datetime.fromtimestamp(ts / 1000, timezone.utc).isoformat() if ts is not None else None
            return {
                "archive_samples": count, "new_samples": new,
                "duplicate_samples": duplicates, "archive_oldest": iso(oldest),
                "archive_newest": iso(newest), "archive_hours": len(hourly),
                "archive_errors": errors,
            }, hourly
        finally:
            db.close()
