"""GATT UUIDs for Sensirion gadgets (MyCO2 firmware 1.5 verified).

See docs/firmware-decompilation.md for the full MyCO2 table and
docs/app-write-path.md for what MyAmbience uses on other gadget types.
"""

DOMAIN = "sensirion_gatt"

# Bluetooth SIG company identifier of Sensirion AG (manufacturer data key).
SENSIRION_MANUFACTURER_ID = 1749


def uuid(short: int) -> str:
    return f"0000{short:04x}-b38d-4985-720e-0f993a68ee41"


def sig_uuid(short: int) -> str:
    return f"0000{short:04x}-0000-1000-8000-00805f9b34fb"


LED_BRIGHTNESS = uuid(0x8101)
LOGGING_INTERVAL = uuid(0x8001)
AVAILABLE_SAMPLES = uuid(0x8002)
REQUESTED_SAMPLES = uuid(0x8003)
DATA_TRANSFER = uuid(0x8004)
FRC = uuid(0x7004)
# Gadget serial used by MyAmbience on other gadget types. MyCO2 1.5 does not
# register service 0x6000; its Device Information has no serial string either.
SERIAL_NUMBER = uuid(0x6001)

# Standard Device Information Service characteristics.
MODEL_NUMBER = sig_uuid(0x2A24)
FIRMWARE_REVISION = sig_uuid(0x2A26)
HARDWARE_REVISION = sig_uuid(0x2A27)
