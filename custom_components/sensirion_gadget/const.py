"""GATT UUIDs and constants for the production MyCO2 gadget."""

import struct

DOMAIN = "sensirion_gadget"


def uuid(short: int) -> str:
    return f"0000{short:04x}-b38d-4985-720e-0f993a68ee41"


LED_BRIGHTNESS = uuid(0x8101)
LOGGING_INTERVAL = uuid(0x8001)
AVAILABLE_SAMPLES = uuid(0x8002)
REQUESTED_SAMPLES = uuid(0x8003)
DATA_TRANSFER = uuid(0x8004)
FRC = uuid(0x7004)
# MyAmbience 3.9.0 (firmware 1.5 gadget app) prefixes every forced
# recalibration with the uint16 little-endian constant 19637. See
# docs/myambience-analysis.md for the static-analysis provenance.
FRC_VERIFICATION_PREFIX = struct.pack("<H", 19637)
FIRMWARE_REVISION = "00002a26-0000-1000-8000-00805f9b34fb"
MODEL_NUMBER = "00002a24-0000-1000-8000-00805f9b34fb"
