"""GATT UUIDs for the production MyCO2 gadget."""

DOMAIN = "sensirion_gadget"


def uuid(short: int) -> str:
    return f"0000{short:04x}-b38d-4985-720e-0f993a68ee41"


LED_BRIGHTNESS = uuid(0x8101)
LOGGING_INTERVAL = uuid(0x8001)
AVAILABLE_SAMPLES = uuid(0x8002)
REQUESTED_SAMPLES = uuid(0x8003)
DATA_TRANSFER = uuid(0x8004)
FRC = uuid(0x7004)
FIRMWARE_REVISION = "00002a26-0000-1000-8000-00805f9b34fb"
MODEL_NUMBER = "00002a24-0000-1000-8000-00805f9b34fb"
