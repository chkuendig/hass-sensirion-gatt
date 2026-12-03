# Supported BLE interfaces

Implementation reference for the production **MyCO2 gadget (firmware 1.5)**.
This document is reconciled from two independent reverse-engineering passes and,
where they disagreed, the firmware wins:

- [`firmware-decompilation.md`](firmware-decompilation.md) — Ghidra static
  analysis of the vendor's own firmware 1.5 OTA image (ground truth).
- [`app-write-path.md`](app-write-path.md) — blutter decompilation of the
  MyAmbience 3.9.0 Android app (how the vendor client drives the device).
- [`myambience-analysis.md`](myambience-analysis.md) — app capability inventory.
- [`firmware-ota.md`](firmware-ota.md) — the OTA / firmware-update path (not
  implemented here; documented only).

See also the public [Sensirion BLE services specification](https://sensirion.github.io/ble-services/)
and the [reference DIY firmware](https://github.com/Sensirion/arduino-ble-gadget).
Note: the DIY ESP32 "CO2" gadget profile and the SHT43 demo board differ from the
production MyCO2 — several app characteristics (Wi-Fi, plain LED, STM32 OTA) apply
only to those and are **not** used by this integration.

All non-DIS characteristics use the Sensirion 128-bit base
`0000xxxx-b38d-4985-720e-0f993a68ee41`; the 16-bit short is given below.

## The 19637 write-confirmation token

The constant **19637 (`0x4CB5`, little-endian bytes `B5 4C`)** is a generic
write-confirmation gate the firmware checks on **four** writable characteristics
(`8101`, `7004`, `7005`, `8102`, and `8110` carries the bare token). A gated write
whose first `uint16` LE ≠ 19637 is **ACKed at the ATT layer but silently dropped** —
this is the "acknowledged but ignored" behaviour seen in the earlier live tests.
The token is a fixed app-side constant, not a per-device secret.

The integration treats this token in two different ways depending on reversibility:

- For the **LED** (reversible display setting) it is embedded in the wire encoding,
  because a HomeKit/light entity cannot prompt for it on every brightness change.
- For **forced recalibration** (irreversible) it is **not** embedded; the service
  requires it to be supplied explicitly on every call, as an authorization gate.

## What the integration implements

### Live temperature, RH and CO₂
Consumed from the Sensirion manufacturer-specific **BLE advertisement** by Home
Assistant's built-in Sensirion BLE integration — not from GATT. The firmware also
exposes these as GATT read/notify characteristics (see "firmware-only" below), but
the advertisement path is preferred and needs no connection.

### Status LED brightness — char `0x8101`, service `0x8100`
Secured write, **4 bytes, write-with-response**:

| offset | bytes | meaning |
|---|---|---|
| 0–1 | `B5 4C` | `uint16` LE **19637** confirmation token (mandatory) |
| 2 | `00` | reserved / ignored |
| 3 | `VV` | brightness **0–255** (the single byte the firmware applies) |

i.e. `encode_brightness(V) → B5 4C 00 VV`. The firmware reads `data[3]` as the
value and checks `data[0:2]` against 19637. **Readback uses a different layout**:
`0x8101` read returns a 4-byte `uint32` LE with the *current stored* brightness in
byte 0 (`[VV,00,00,00]`), re-published after every write (valid or not). The
integration writes the 4-byte form and then verifies success against this readback;
a GATT ACK alone is not proof of success.

> Correction: earlier notes claimed a plain 1-byte (or plain 4-byte LE) brightness
> write with "no verification". That is **wrong for firmware 1.5** — both fail the
> token check and are dropped. The blutter secured/plain branch assignment (marked
> "inferred") was inverted; the firmware disassembly is authoritative.

### Data logger — service `0x8000`
- `0x8001` `Logging Interval [ms]` — `uint32` LE ms, read/write.
- `0x8002` `Available Samples` — `uint16`, read.
- `0x8003` `Requested Samples` — `uint16`, read/write.
- `0x8004` `Data Transfer` — 20-byte **notify**; writing the transfer trigger
  starts streaming. History sample types 7 and 9 are supported; a download retains
  raw timestamped measurements (optionally recording gaps), merges valid samples,
  and publishes hourly external statistics.
- Changing the interval can discard logged data → requires explicit confirmation.

### Forced recalibration (FRC) — char `0x7004`, service `0x7000`
Accepted write = **4 bytes: `uint16` LE 19637, then `uint16` LE reference ppm**.
On token mismatch the firmware performs no recalibration but still ACKs. FRC is
**irreversible** (overwrites factory calibration), so the service:
- does **not** embed the verification token — it must be supplied explicitly;
- requires a stable, independently measured reference and explicit confirmation;
- never treats a GATT ACK as calibration success.

### Device information — service `0x180A` (standard Bluetooth base)
Model Number `0x2A24` = `"Sensirion MyCO2"`, Firmware Revision `0x2A26` = `"1.5"`
(used by the integration). Firmware also exposes Manufacturer `0x2A29`
(`"Sensirion AG"`), Hardware Revision `0x2A27` (`"2"`), and System ID `0x2A23`
(FICR-derived; there is no `0x2A25` serial string and no `0x6001`).

## Firmware-only characteristics (registered, not used by the app)

Candidates for future guarded services — **none are implemented today**:

| UUID | what the firmware does | notes |
|---|---|---|
| `0x7001` CO₂, `0x1235` RH, `0x2235` °C | read + **notify** live values | a connection-based live feed, alternative to advertisement parsing |
| `0x7002` Feature Set, `0x7003`/serial, `0x7006` | read-only diagnostics | |
| `0x7005` | token-gated 4-byte write → SCD command code 4 (only in SCD state 1/3) | exact SCD4x op **unknown**; irreversible class → treat like FRC |
| `0x8102` | token-gated 8-byte write; `data[5:8]` = 3-byte value, all-zero = disable | likely auto-dim/timed-display; purpose **unknown** |
| `0x8110` `Ping Minion` | token-only 2-byte write; flashes a paired AQ Minion satellite blue | out of current scope |

## Not implemented (by design)

No production firmware export, OTA/firmware update, debug/serial access, or any
irreversible token-gated command (`0x7005`) is implemented here. The OTA path
(Nordic Secure DFU, ECDSA-signed package from ST's server) is documented in
[`firmware-ota.md`](firmware-ota.md) for reference only; MyAmbience remains the
only supported updater.
