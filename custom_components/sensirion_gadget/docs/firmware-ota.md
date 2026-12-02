# MyCO2 firmware / OTA path — MyAmbience 3.9.0 analysis

Static analysis of the Sensirion MyAmbience Android app 3.9.0 (134) Dart AOT
snapshot (blutter output in `/home/paseo/Projects/myam-re/out/`, see
[myambience-analysis.md](myambience-analysis.md) for provenance), plus public
release-metadata queries (2026-12-02) purely for field/format identification.
No hardware was contacted, nothing was flashed, no integration code changed.

## 1. MCU — the production MyCO2 is Nordic nRF5x, not STM32WB, not ESP32

The `stm32wb_*` file names in the app are misleading: **that update path does
not serve the MyCO2**. Routing is decided by
`GadgetTypes.fwUpdateProtocol(gadgetType)` (asm/myambience/logic/models/
gadget_type.dart, 0x5b4fcc) via the const map at [pp+0x26348]
`Map<GadgetType, GadgetFwUpdateProtocol>(13)`:

| GadgetType (pp names) | fwUpdateProtocol |
|---|---|
| **MyCO2** | **nordicDfu** |
| SHT43 DB (SHT43 DemoBoard) | stm32wb |
| AQ Minion, SHT40 Gadget | nordicDfu |
| DIY "CO2" and all others | none (index 0, name unknown) |

`ui/screens/firmare_update_screen/firmware_update_screen.dart::build`
(0x69c5dc ff) routes `stm32wb` → `Stm32wbFirmwareUpdateForGadgetScreen` and
`nordicDfu` → `NordicFirmwareUpdateScreen`, otherwise throws
`"FW update is not supported for "`. The Nordic screen is the MyCO2 path: it
calls `package:nordic_dfu` (`NordicDfu::setAddressMapping`,
`NordicDfu::startDfu`, method channel `"dev.steenbakker.nordic_dfu/method"`).

Confirmation from the downloaded artifacts (see §4): the MyCO2 1.5/1.4
release payload is a **Nordic DFU zip** whose `Application.bin` has an
nRF5x-style vector table (flash at `0x00000000`, app linked above a SoftDevice
ending at `0x1B000`); the SHT43-DB release is a raw STM32 image
(`0x080xxxxx` vectors) and only that product is streamed by
`stm32_ota_controller.dart` / `stm32wb_gadget_updater.dart`.

So: production MyCO2 = **Nordic nRF5x SoC** (Cortex-M, Nordic Secure DFU
bootloader; exact part and SoftDevice unknown — 16 KB RAM class, init packet
`sd_req 0x0187`). SHT43 demo board = STM32WB. The **DIY "CO2" gadget profile
is ESP32** ([arduino-ble-gadget](https://github.com/Sensirion/arduino-ble-gadget))
and is a separate code path again: MyAmbience 3.9.0 assigns it protocol
"none" (no OTA at all). Correction: [protocol.md](protocol.md) and
myambience-analysis.md previously stated the app reboots *the MyCO2* into
STM32WB OTA mode — that conflates the SHT43-DB path with MyCO2.

## 2. Firmware fetch (shared by both protocols)

`logic/web/firmware_api_client.dart`:

- `fetchSupportedVersions(type)` (0x5b077c) and `fetchRelease(type, version)`
  (0x5de084) interpolate:
  `"https://api.smartobjectserver.com" + "/api/hardware_products/" + <type> +
  "/firmware_releases/" [+ <version>]` — i.e.
  `https://api.smartobjectserver.com/api/hardware_products/MyCO2/firmware_releases/1.5`.
- GET with header `"ACCEPT": "application/json"` (capital, sic). Non-200 →
  `FirmwareApiException("error (statusCode = …) getting supported versions
  for device type … via url: …")`.
- `fetchSupportedVersions` checks key `"supported_versions"` (List<String>);
  `FirmwareDataSource.getLatestSupportedVersion` returns its first entry
  (inferred — the list-selector GDT call is not resolvable from the dump;
  server order is newest-first).
- `fetchRelease` returns the decoded `Map<String, dynamic>`; both consumers
  read **only the `"data"` key**. There is no separate binary URL: the whole
  firmware is **base64-embedded in the JSON**.

Live GET (2026-12-02, `MyCO2`): `{"supported_versions":["1.5","1.4"]}`.
Release JSON for `MyCO2` 1.5 (41065 bytes):

| field | value |
|---|---|
| `name` | `"MyCO2 Firmware 1.5"` (unused by the app) |
| `version` | `"1.5"` (unused by the app) |
| `data` | base64 String, 40960 chars → 30720 bytes ZIP |
| `sha1` | `89d3711a387448c1e6253cd88640b10ab269b215` — **not verified by the app** (no `"sha1"` string anywhere in the snapshot) |

The Nordic screen (`_fetchLatestVersion`) base64-decodes `"data"` and saves
it to `<appDocuments>/release.zip`; the STM32WB cubit
(`Stm32wbGadgetFwUpdateCubit::_fetchNewFirmware`) saves
`release_<productId>_<version>.zip` and logs
`"Downloaded Firmware … for gadget type …"`. TLS note:
`FirmwareDataSource`'s constructor installs a bad-certificate callback that
accepts any certificate whose host equals `"api.smartobjectserver.com"`.
Operator of smartobjectserver.com: unknown (serves both Nordic- and
STM32WB-based Sensirion products: MyCO2, SHT40-Gadget, AQ-Minion, SHT43-DB).

## 3. BLE transfer

### MyCO2 path — Nordic Secure DFU (delegated to a plugin)

`nordicdfu_firmware_update_screen.dart`:

- `_updateFirmware` (0x5b5138): `_expectedDfuUuid(deviceId)` →
  `NordicDfu::setAddressMapping(…)` → `NordicDfu::startDfu(uuid, filePath,
  DfuEventHandler)`. `_expectedDfuUuid` (0x5b6d40) trims the id, splits by
  `":"`, parses **12 components with `int.parse(radix: 32)`** (else
  `"bad MAC: …"`), increments with carry and rejoins — the DFU-mode device
  address is derived as device address + 1 (Nordic bootloader convention).
- Progress via DfuEventHandler closures: `"Firmware update progress: N% for
  device …"`, `"Firmware update completed for device …"`,
  `"Firmware update failed for device … with error …"`. Plugin option strings
  present: `"forceDfu"`,
  `"enableUnsafeExperimentalButtonlessServiceInSecureDfu"`,
  `"numberOfPackets"`, `"filePath"`, `"fileInAsset"`.
- The on-air protocol is the standard **Nordic Secure DFU** (public spec, not
  reimplemented in the app): service
  `0000fe59-0000-1000-8000-00805f9b34fb`, DFU Control Point
  `8ec90001-f315-4f60-9fb8-83883039ea50` (write/indicate, op-code state
  machine), DFU Packet `8ec90002-…` (write w/o response, 244-byte default
  PRN chunks), optional buttonless `8ec90003-…`. How the production MyCO2
  enters DFU mode (buttonless characteristic vs. physical action):
  **unknown** — the app hands the address/zip to the plugin and the plugin
  scans for the DFU-mode device.

### SHT43-DB path — the STM32WB FUOTA protocol (`stm32_ota_controller.dart`)

Documented as a protocol spec (app bytes + ST
[AN5247](https://www.st.com/resource/en/application_note/an5247-overtheair-application-and-wireless-firmware-update-for-stm32wb-series-microcontrollers-stmicroelectronics.pdf)):

1. **Reboot to OTA (normal mode)** —
   `GadgetController::rebootStm32wbDeviceToOtaMode` (0x644b24) writes
   `const [0x1, 0x7, 0x20]` to characteristic
   `0000fe11-8e22-4541-9d4c-21edae82ed19` in service
   `e6686821-f5b0-417f-aa27-89d1a1ae5425`, `withoutResponse`. Per AN5247
   Table 1: byte 0 = boot mode (0x01 = jump to OTA application), byte 1 =
   first sector index (7), byte 2 = sectors to erase (0x20 = 32). Retried up
   to 6× (`"sending ota reboot command… [retry: N]"`).
2. **OTA-mode detection** — the OTA app advertises with the gadget's short ID
   **+ 1** (`_addToShortId(±1)`, `_expectedGadgetShortIdFromOtaShortId` =
   −1). The updater waits via `Future.any(_waitForDeviceInOtaMode,
   _waitForDeviceInNormalMode)` with a 2 s cycle timeout and
   `"Device detection timeout (60 sec)"`; `_waitForDeviceInNormalMode`
   matches `utils.extractShortId(advertisement manufacturer data)`.
3. **OTA service** (AN5247 "OTA FW update")
   `0000fe20-cc7a-482a-984a-7f2ed5b3e58f`:
   - `0000fe22-8e22-4541-9d4c-21edae82ed19` **Base Address** (write w/o
     response): `setStartAppUpdateOfStm32wbDevice` (0x642cc8) writes
     `[0x04, 0x00, 0xE0, 0x00]` (action 0x04 = start user-application upload,
     address 0x00E000 — Sensirion/older-ST action codes; AN5247 Rev 8
     documents 0x00/0x01/0x02/0x07/0x08 instead);
     `setCompleteFwTransferToStm32wbDevice` (0x63ddb4) writes 1 byte `0x0E`;
     `setCancelFwTransferToStm32wbDevice` (0x642b6c) writes 1 byte `0x10`.
   - `0000fe23-…` **Confirmation** (notify/indicate, 1 byte): subscribed
     before "complete" (`startRebootNotificationStream`); the app `firstWhere`
     for the reboot indication — missing → `"Reboot notification timeout"`.
   - `0000fe24-…` **OTA raw data** (write w/o response): firmware chunks.
4. **Chunking / flow control** — `_transferFirmwareToDeviceInOtaMode`
   (0x642608): `requestMtu()` first, chunk size = **negotiated MTU − 3**
   (`sub x4, x1, #3`); `File.readAsBytes()`, then `sublist(start,end)`
   chunks to FE24, each write awaited (`withoutResponse`) with a **5 ms
   `Future.delayed` after every chunk**; no per-chunk BLE acknowledgement.
   Progress emitted as `Stm32WbFwUpdateEvent` (step + double fraction).
   AN5247 itself specifies 248-byte raw-data splits (ATT MTU 251).
5. **Finish / failure** — complete → FE23 reboot indication → device returns
   to normal mode (short ID back), `_waitForDeviceInNormalMode` 10 s
   (`"Rebooting … timed out (10 sec)"`, 6 retries,
   `"Sending reboot command to … failed"`). Failure → wait 5 s → cancel
   (0x10) → `"could not send cancel fw transfer msg to …"` → reboot to normal
   mode. `Stm32wbFirmwareUpdateForOtaModeDeviceScreen`
   (restore_gadgets_screen) handles a device found already in OTA mode
   (`startUpdateFromOta`).

## 4. Downloaded file format (header inspection only, kept in /tmp)

**MyCO2 1.5** (`data` → 30720 bytes, `PK\x03\x04…`, JSON sha1 verified):

| entry | size | observations |
|---|---|---|
| `manifest.json` | 154 | `{"manifest":{"application":{"bin_file":"Application.bin","dat_file":"Application.dat"}}}` — standard `nrfutil pkg generate` layout |
| `Application.bin` | 30088 | Cortex-M vector table: initial SP `0x20003F70`, reset `0x0001B0D5` → flash at `0x00000000`, app above a SoftDevice ending at `0x1B000` (nRF5x memory map; 16 KB RAM class) |
| `Application.dat` | 142 | protobuf DFU init packet: `fw_version 10500` (= 1.5.0), `hw_version 51`, `sd_req 0x0187`, `application_size 30088`, SHA-256 hash + 64-byte ECDSA-P256 signature |

**MyCO2 1.4**: same layout (40920 base64 chars, sha1
`e9ae74f3b352daec8765441fcc58eee83dce6ad1`, decoded size unknown at header
level — same `PK` zip, not further parsed).

**SHT43-DB 1.0.0** (contrast): `"name": "SHT43_DB-1_0_0.bin"`, raw 67138-byte
`.bin`, vector table SP `0x20003000`, reset `0x080075C1` → STM32 flash
mapping — consistent with the FE24 raw streaming path. So the MyCO2 firmware
is **signed** at the DFU-package level (ECDSA init packet; the Nordic
bootloader verifies it), the SHT43-DB image carries no app-visible signature.

## 5. ESPHome feasibility

**Production MyCO2: no.** It is a Nordic nRF5x part running a SoftDevice and
the Nordic Secure DFU bootloader. ESPHome's supported platforms are
ESP32/ESP8266, RP2040, Beken/LibreTiny, host — plus, since 2025.8, an
[nRF52 platform](https://esphome.io/components/nrf52) (Zephyr/NCS) that
targets nRF52840-class boards and expects an MCUboot/Adafruit/DFU bootloader
flashed via SWD or UF2. The MyCO2's legacy part (16 KB RAM class, app at
`0x1B000` above an S130-era SoftDevice, Nordic Secure DFU layout) does not
fit that platform, and replacing the bootloader needs SWD access to a sealed
consumer product. Not viable.

**Realistic ESPHome path: build the ESP32 DIY gadget, not convert the MyCO2.**
ESP32 + SCD4x on I²C ([`scd4x` sensor](https://esphome.io/components/sensor/scd4x)
— CO₂/temperature/humidity) + LED (`light`/`output`), Wi-Fi + native API.
That replicates the [arduino-ble-gadget](https://github.com/Sensirion/arduino-ble-gadget)
DIY "CO2" profile's function; optionally
[`esp32_ble_server`](https://esphome.io/components/esp32_ble_server) can
define custom GATT services/characteristics by UUID (read/write/notify,
`on_write` automations), so the Sensirion gadget UUID layout could be mimicked
for MyAmbience — which would classify it as the DIY type (plain uint32 LED
write, fwUpdateProtocol "none", i.e. no OTA). ESPHome would talk to its own
SCD4x, not to the MyCO2's sensor.

## Caveats

- AOT pseudocode reconstruction, not runtime traces; argument positions are
  static. Durations were rebuilt from immediates (5 ms chunk pacing, 5 s
  cancel delay, 10 s normal-mode wait, 2 s scan cycle, 60 s scan budget).
- GDT-dispatched selectors (e.g. which `supported_versions` entry is "the
  latest") are not resolvable from the dump — marked inferred.
- Firmware downloads were used only to identify container/file format; no
  parsing beyond headers/manifest, no flashing, no redistribution.
