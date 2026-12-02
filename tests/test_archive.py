"""Deduplication and hourly aggregate tests; no Home Assistant needed."""
from datetime import datetime, timezone, timedelta
import csv
from pathlib import Path
import importlib.util
import sqlite3
import tempfile
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/sensirion_gadget/archive.py"
spec = importlib.util.spec_from_file_location("myco2_archive", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

BASE = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
MAC = "AABBCCDDEEFF"


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, self.folder)
        self.archive = module.HistoryArchive(self.folder, MAC)

    def export(self, filename, slots, shift_seconds=0, conflict=False):
        path = self.folder / f"{MAC}_{filename}.csv"
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(("timestamp_utc", "temperature_c", "humidity_pct", "co2_ppm"))
            for slot in slots:
                timestamp = BASE + timedelta(seconds=slot * 300 + shift_seconds)
                writer.writerow((timestamp.isoformat(), 20 + slot * 0.1, 50,
                                 600 + slot + (1000 if conflict else 0)))
        return path

    def test_partial_reimports_fill_gaps_and_deduplicate(self):
        self.export("01", [0, 1, 3, 5, 6])
        self.export("02", [0, 1, 2, 3, 4, 5, 6], shift_seconds=70)
        summary, hourly = self.archive.sync()
        self.assertEqual(summary["archive_samples"], 7)
        self.assertEqual(summary["new_samples"], 7)
        self.assertEqual(summary["duplicate_samples"], 5)
        self.assertEqual(summary["archive_errors"], [])
        self.assertEqual(len(hourly), 1)
        self.assertEqual(hourly[0][7:10], (600, 606, 603.0))
        summary2, hourly2 = self.archive.sync()
        self.assertEqual(summary2["new_samples"], 0)
        self.assertEqual(summary2["archive_samples"], 7)
        self.assertEqual(hourly, hourly2)

    def test_align_one_slot_clock_drift(self):
        self.export("01", [0, 1, 2, 3, 4])
        self.export("02", [0, 1, 2, 3, 4, 5], shift_seconds=190)
        summary, _ = self.archive.sync()
        self.assertEqual(summary["archive_samples"], 6)
        self.assertEqual(summary["duplicate_samples"], 5)
        self.assertEqual(summary["archive_errors"], [])

    def test_conflicting_values_kept_only_in_original_csv(self):
        self.export("01", [0, 1, 2, 3])
        bad = self.export("02", [0, 1, 2, 3], conflict=True)
        summary, _ = self.archive.sync()
        self.assertEqual(summary["archive_samples"], 4)
        self.assertEqual(len(summary["archive_errors"]), 1)
        self.assertTrue(bad.exists())

    def test_hour_boundaries(self):
        self.export("01", [10, 11, 12, 13])
        summary, hourly = self.archive.sync()
        self.assertEqual(summary["archive_hours"], 2)
        self.assertEqual([h[-1] for h in hourly], [2, 2])


if __name__ == "__main__":
    unittest.main()
