# MyCO2 GATT protocol notes

Production Sensirion MyCO2 (SCD4x) gadget, firmware 1.5. All multi-byte
values are **little-endian**. Base UUID:
`0000xxxx-b38d-4985-720e-0f993a68ee41`.

This integration only talks to the production gadget. The DIY gadget
profile (ESP32, [arduino-ble-gadget](https://github.com/Sensirion/arduino-ble-gadget))
shares the UUID layout but differs in the write formats below; the app
distinguishes the two with a per-gadget-type `secredLedBrightness` setting
that only the MyCO2 type has.

## Services used

| Service | Characteristic | Access | Format |
|---|---|---|---|
| Data logger `8000` | `8001` interval | read, write | uint32 ms |
| | `8002` available samples | read | uint16 |
| | `8003` requested samples | read, write | uint16 |
| | `8004` transfer | notify | 20-byte packets |
| Device settings `8100` | `8101` LED brightness | read, write | read: uint32 (0–255); **write: 1 byte** |
| SCD control `7000` | `7004` forced recalibration | write | 4 bytes, see below |
| Device Information `180a` | `2a26` firmware, `2a24` model | read | strings |

The published [Sensirion BLE services
YAML](https://sensirion.github.io/ble-services/) has a typo: it lists 8003
for data notifications; the firmware (and the vendor PDF before it) uses
8004. The YAML also documents no LED characteristic at all — 8101 and the
write formats below come from MyAmbience 3.9.0 static analysis and live
GATT observation (see [myambience-analysis.md](myambience-analysis.md)).

## Write formats (from the MyAmbience app)

- **LED brightness (8101):** one unsigned byte, 0–255. A four-byte
  unsigned write is acknowledged by firmware 1.5 but **ignored** —
  verified live (readback stayed 128 after a uint32 write of a different
  value). MyAmbience takes a different code path per gadget type and sends
  the single byte only for the MyCO2 type.
- **Forced recalibration (7004):** `uint16 LE 19637` (0x4CB5) followed by
  `uint16 LE reference ppm`. The first two bytes are what the official
  spec calls the "Sensirion internal verification code"; in MyAmbience it
  is a fixed constant, not a per-device secret. **FRC is irreversible.**
- **Logging interval (8001):** uint32 ms, matches the official spec.
  Changing it erases the onboard log (confirmed live).
- **Alternative device name (8120):** ASCII string, but the MyCO2 gadget
  type never uses it — MyAmbience stores phone-local names for MyCO2 and
  only writes 8120 for other gadget types.

## History download

Subscribing to `8004` notifications triggers the transfer. First packet is
a 20-byte header (`uint16 zero`, `uint16 sample_type`, `uint32 interval`,
`uint32 age`, `uint16 count`), followed by sequence-indexed packets.
Sample types 7 (2 samples × 8 bytes) and 9 (3 samples × 6 bytes) encode
`uint16 temperature` (−45 + 175·raw/65535), `uint16 humidity`
(100·raw/65535), `uint16 CO₂ ppm`, ordered oldest-first.

Dropped notifications leave gaps; packet sequence determines absolute
sample indices, so partial exports can still be positioned correctly
(see the `allow_partial` download option).

## Firmware updates

The app updates the MyCO2 over **Nordic Secure DFU** (service
`0000fe59-…-00805f9b34fb`; the gadget is Nordic nRF5x, not ESP32 and not the
STM32WB used by the SHT43 demo board). Version metadata and the release
payload come from ST's OTA API,
`https://api.smartobjectserver.com/api/hardware_products/MyCO2/firmware_releases/`
(`supported_versions` currently lists 1.5 and 1.4; the release JSON embeds
the firmware base64 in its `data` field). Sensirion publishes no firmware
file; the integration deliberately implements no OTA path. Details:
[firmware-ota.md](firmware-ota.md).
