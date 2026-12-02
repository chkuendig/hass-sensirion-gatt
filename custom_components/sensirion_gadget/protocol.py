"""Strict MyCO2 logger decoding, independent of Home Assistant.

Sources: Sensirion BLE services (download sample types 7 and 9) and
arduino-ble-gadget's Download.cpp. The published service YAML incorrectly
duplicates UUID 8003 for the notifications; the firmware uses 8004.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
import struct


class ProtocolError(ValueError):
    """Unexpected gadget response."""


def decode_uint(data: bytes, size: int) -> int:
    if len(data) != size:
        raise ProtocolError(f"Expected {size} bytes, got {len(data)}")
    return int.from_bytes(data, "little")


def decode_brightness(data: bytes) -> int:
    """Decode a known 0–255 LED setting without interpreting reserved bits."""
    value = decode_uint(data, 4)
    if value > 255:
        raise ProtocolError("Unknown LED brightness encoding")
    return value


@dataclass(frozen=True)
class HistoryHeader:
    sample_type: int
    interval_ms: int
    age_ms: int
    count: int
    newest: datetime

    @classmethod
    def parse(cls, packet: bytes, received_at: datetime) -> "HistoryHeader":
        if len(packet) != 20 or packet[:2] != b"\0\0":
            raise ProtocolError("Missing or invalid history header")
        sample_type, interval, age, count = struct.unpack_from("<HIIH", packet, 4)
        if sample_type not in (7, 9):
            raise ProtocolError(f"Unsupported MyCO2 history sample type {sample_type}")
        if not interval:
            raise ProtocolError("Zero logging interval")
        return cls(sample_type, interval, age, count, received_at - timedelta(milliseconds=age))

    @property
    def stride(self) -> int:
        return 8 if self.sample_type == 7 else 6

    @property
    def samples_per_packet(self) -> int:
        return 2 if self.sample_type == 7 else 3


@dataclass(frozen=True)
class HistorySample:
    timestamp: datetime
    temperature: float
    humidity: float
    co2: int


class HistoryDecoder:
    """Decode sequence-indexed samples; never silently shift timestamps."""

    def __init__(self, header: HistoryHeader, allow_partial: bool = False) -> None:
        self.header = header
        self.allow_partial = allow_partial
        self.sequence = 1
        self.samples: list[HistorySample] = []
        self.packet_count = (
            header.count + header.samples_per_packet - 1
        ) // header.samples_per_packet

    @property
    def complete(self) -> bool:
        return len(self.samples) == self.header.count

    @property
    def finished(self) -> bool:
        return self.sequence > self.packet_count

    def add(self, packet: bytes) -> None:
        if self.finished:
            raise ProtocolError("Unexpected additional history packet")
        if len(packet) != 20:
            raise ProtocolError(f"Invalid history packet length {len(packet)}")
        sequence = decode_uint(packet[:2], 2)
        if sequence < self.sequence or sequence > self.packet_count:
            raise ProtocolError(f"Invalid history packet sequence {sequence}")
        if sequence != self.sequence and not self.allow_partial:
            raise ProtocolError(f"History sequence mismatch: expected {self.sequence}, got {sequence}")
        header = self.header
        # Packet number, not received count, determines the timestamp. Gaps
        # therefore remain gaps even when an opt-in partial export is enabled.
        start = (sequence - 1) * header.samples_per_packet
        count = min(header.samples_per_packet, header.count - start)
        for index in range(count):
            t_raw, rh_raw, co2 = struct.unpack_from("<HHH", packet, 2 + index * header.stride)
            timestamp = header.newest - timedelta(
                milliseconds=(header.count - start - index - 1) * header.interval_ms
            )
            self.samples.append(HistorySample(timestamp, -45 + 175 * t_raw / 65535,
                                              100 * rh_raw / 65535, co2))
        self.sequence = sequence + 1
