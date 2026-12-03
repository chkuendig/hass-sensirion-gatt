# MyAmbience 3.9.0 analysis — what the official app does

> **Superseded on the LED write.** This early app-only pass concluded the MyCO2
> LED was a "secured, 1-byte write". Firmware decompilation later proved the
> accepted write is 4 bytes `B5 4C 00 VV` (19637 token + brightness in byte 3);
> the blutter secured/plain branch was inverted. See
> [firmware-decompilation.md](firmware-decompilation.md),
> [app-write-path.md](app-write-path.md) and [protocol.md](protocol.md) for the
> corrected, authoritative format. Kept as a record of the investigation.

Static analysis of the Sensirion MyAmbience Android app (version 3.9.0,
build 134, XAPK SHA-256
`ddf3cbca4b04d9b0a7a56c66d970d7ec5b58311880ec892f8f269e00cdf81e3f`).
The device logic is a Flutter **Dart AOT snapshot** (`libapp.so`, Dart
3.12.2, arm64, compressed pointers); symbol, class and function recovery
was done with [blutter](https://github.com/worawit/blutter). No hardware
was contacted for this analysis and nothing was executed against the
device. Work log: `maintenance/2026-12-02-scd4x-gatt/` in the Home
Assistant host repository.

## Gadget-type capability map

The app carries one codebase for all Sensirion gadget types and gates
features with a `Map<GadgetType, List<GadgetSetting>>`:

| Capability | Characteristic | MyCO2 | DIY "CO2" | Other types |
|---|---|---|---|---|
| Logging interval (uint32 ms) | 8001 | yes | yes | yes |
| LED brightness | 8101 | **secured, 1-byte write** | plain, uint32 write | some types |
| Forced recalibration | 7004 | yes (magic + ppm) | yes (ppm only) | — |
| Device name | 8120 | **no** (phone-local) | no | DIY/O3 types only |
| Wi-Fi SSID/PWD | 8171/8172 | no | **yes** | some DIY |
| Advertise sensor data | 8130 | no | no | demo board |
| Calibration certificate | — | no | no | SHT43 demo board |
| Battery, serial, firmware | reads | yes | yes | yes |
| Firmware OTA (Nordic Secure DFU) | BLE DFU | yes | no OTA | yes (varies) |

The string `secredLedBrightness` found in earlier string analysis is the
enum name of the MyCO2-only secured LED setting (`GadgetSetting` index 1);
the plain `ledBrightness` (index 0) is the DIY variant.

## Recovered write formats

See [protocol.md](protocol.md) for the formats themselves. Provenance:

- `GadgetController::setLedBrightness(this, value, secured)` at snapshot
  address 0x81b4f4 branches on the `secured` flag: the secured path
  builds a one-byte `Uint8List`, the plain path calls
  `encodeUInt32(value, Endian)`. The `secured` flag is exactly the
  per-gadget-type `secredLedBrightness` setting membership.
- `GadgetController::setFrcValue` at 0x81b618 concatenates two
  `encodeUInt16` results: the literal constant **19637** and the measured
  reference ppm. This is the "Sensirion internal verification code" of the
  published spec — a fixed prefix, not a per-device secret.
- `GadgetController::setGadgetName` ASCII-encodes the name and writes
  characteristic 8120 — but is unreachable for the MyCO2 type.
- `DownloadController::setLoggingInterval` writes uint32 ms to 8001,
  matching the official specification.

## Firmware update path

- `firmware_api_client.dart` builds
  `https://api.smartobjectserver.com/api/hardware_products/<type>/firmware_releases/<version>`
  with an `ACCEPT: application/json` header. Live query (2026-12-02) for
  `MyCO2` returns `{"supported_versions":["1.5","1.4"]}`.
- The app routes firmware updates per gadget type
  (`GadgetTypes.fwUpdateProtocol`): **MyCO2 → Nordic Secure DFU** via
  `package:nordic_dfu`; the SHT43 demo board → the STM32WB FUOTA path in
  `stm32wb_gadget_updater.dart` / `stm32_ota_controller.dart`; DIY gadgets
  have no OTA. See [firmware-ota.md](firmware-ota.md) for the full protocol.
- There is no Sensirion download page or published firmware file; releases
  (including the base64 firmware in the `data` field) come from ST's
  smart-object OTA service at update time. Restore-after-failed-update is
  documented only for the SHT43 demo board.

## Not found

- No per-device keys, no pairing/bonding logic for MyCO2 (only the SHT43
  demo board pairs), no hidden debug or serial interface for the
  production gadget.
- No write protection on 8101 beyond the payload-format difference.

## Caveats

- Findings are from AOT pseudocode, not runtime traces; argument
  reconstruction is static. The one-byte LED write is consistent with the
  live observation that a uint32 write is ignored, but has not been
  exercised against hardware by this analysis.
- The FRC constant is documented here and used as the integration's
  default verification prefix. Forced recalibration remains irreversible;
  the integration requires explicit confirmation and never retries.
