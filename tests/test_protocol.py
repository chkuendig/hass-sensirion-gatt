"""Pure protocol tests (no Bluetooth or Home Assistant required)."""

import datetime as dt
import importlib.util
from pathlib import Path
import struct
import sys
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/sensirion_gadget/protocol.py"
spec = importlib.util.spec_from_file_location("myco2_protocol", path)
protocol = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = protocol
spec.loader.exec_module(protocol)

NOW = dt.datetime(2026, 12, 2, 12, tzinfo=dt.timezone.utc)


def header(kind=9, interval=60000, age=500, count=4):
    return struct.pack("<HHHIIH", 0, 0, kind, interval, age, count).ljust(20, b"\x00")


def packet(seq, kind, samples):
    return (struct.pack("<H", seq) + b"".join(
        struct.pack("<HHH", *s) + (b"\x00\x00" if kind == 7 else b"")
        for s in samples
    )).ljust(20, b"\x00")


class ProtocolTests(unittest.TestCase):
    def test_brightness(self):
        self.assertEqual(protocol.decode_brightness(bytes.fromhex("ff000000")), 255)
        for raw in (b"\xff", bytes.fromhex("00010000")):
            with self.assertRaises(protocol.ProtocolError):
                protocol.decode_brightness(raw)

    def test_encode_brightness_secured_format(self):
        # MyCO2 secured LED write: 19637 token (LE) + reserved 0 + value byte.
        self.assertEqual(protocol.encode_brightness(0x40), b"\xb5\x4c\x00\x40")
        self.assertEqual(protocol.encode_brightness(0), b"\xb5\x4c\x00\x00")
        self.assertEqual(protocol.encode_brightness(255), b"\xb5\x4c\x00\xff")
        for bad in (-1, 256):
            with self.assertRaises(protocol.ProtocolError):
                protocol.encode_brightness(bad)

    def test_newest_and_partial_final_packet(self):
        h = protocol.HistoryHeader.parse(header(), NOW)
        d = protocol.HistoryDecoder(h)
        d.add(packet(1, 9, [(0, 0, 400), (65535, 65535, 500), (32768, 32768, 600)]))
        d.add(packet(2, 9, [(0, 0, 700)]))
        self.assertTrue(d.complete)
        self.assertEqual([s.co2 for s in d.samples], [400, 500, 600, 700])
        self.assertEqual(d.samples[1].temperature, 130)
        self.assertEqual(d.samples[1].humidity, 100)
        self.assertEqual(d.samples[-1].timestamp, NOW - dt.timedelta(milliseconds=500))
        self.assertEqual(d.samples[0].timestamp, NOW - dt.timedelta(seconds=180.5))

    def test_legacy_stride(self):
        h = protocol.HistoryHeader.parse(header(kind=7, count=3), NOW)
        d = protocol.HistoryDecoder(h)
        d.add(packet(1, 7, [(0, 0, 500), (0, 0, 600)]))
        d.add(packet(2, 7, [(0, 0, 700)]))
        self.assertEqual([s.co2 for s in d.samples], [500, 600, 700])

    def test_reject_corruption(self):
        for data in (header(kind=0), header(interval=0), header()[:19], packet(1, 9, [])):
            with self.assertRaises(protocol.ProtocolError):
                protocol.HistoryHeader.parse(data, NOW)
        d = protocol.HistoryDecoder(protocol.HistoryHeader.parse(header(), NOW))
        for data in (packet(2, 9, []), packet(1, 9, [])[:19]):
            with self.assertRaises(protocol.ProtocolError):
                d.add(data)
        d.add(packet(1, 9, [(0, 0, 500)] * 3))
        with self.assertRaises(protocol.ProtocolError):
            d.add(packet(1, 9, [(0, 0, 500)] * 3))

    def test_partial_keeps_timestamp_gap(self):
        h = protocol.HistoryHeader.parse(header(count=7), NOW)
        decoder = protocol.HistoryDecoder(h, allow_partial=True)
        decoder.add(packet(1, 9, [(0, 0, 400)] * 3))
        decoder.add(packet(3, 9, [(0, 0, 900)]))
        self.assertTrue(decoder.finished)
        self.assertFalse(decoder.complete)
        self.assertEqual(len(decoder.samples), 4)
        self.assertEqual(decoder.samples[-1].timestamp, h.newest)
        self.assertEqual(decoder.samples[-1].timestamp - decoder.samples[2].timestamp,
                         dt.timedelta(minutes=4))

    def test_empty_header(self):
        d = protocol.HistoryDecoder(protocol.HistoryHeader.parse(header(count=0), NOW))
        self.assertTrue(d.complete)


if __name__ == "__main__":
    unittest.main()
