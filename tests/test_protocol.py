"""Pure protocol tests for the MyCO2 GATT decoder.

protocol.py has no Home Assistant dependency, so it is loaded straight from
its file to keep these tests runnable with only pytest installed.
"""
import importlib.util
from pathlib import Path

PROTOCOL_PATH = Path(__file__).parents[1] / "custom_components" / "sensirion_gadget" / "protocol.py"
_spec = importlib.util.spec_from_file_location("sensirion_gadget_protocol", PROTOCOL_PATH)
protocol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(protocol)


def test_header_sample_type_7():
    import struct
    from datetime import datetime, timezone
    packet = struct.pack("<HHHIIH", 0, 0, 7, 300000, 1000, 4).ljust(20, b"\0")
    header = protocol.HistoryHeader.parse(packet, datetime(2026, 12, 2, tzinfo=timezone.utc))
    assert header.interval_ms == 300000
    assert header.count == 4
    assert header.samples_per_packet == 2


def test_brightness_decode_rejects_large_values():
    assert protocol.decode_brightness(b"\x80\0\0\0") == 128
    try:
        protocol.decode_brightness(b"\x00\x01\0\0")
        raise AssertionError("expected ProtocolError")
    except protocol.ProtocolError:
        pass
