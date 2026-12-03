# MyCO2 firmware 1.5 — GATT decompilation

Static decompilation of the production **MyCO2 firmware 1.5** application image,
the vendor's own publicly downloadable OTA package, analyzed locally for
interoperability. This is the firmware-grounded ground truth for the integration;
where it contradicts the app-derived docs ([protocol.md](protocol.md),
[myambience-analysis.md](myambience-analysis.md),
[apk-blutter-findings.md](apk-blutter-findings.md)) the firmware wins and the
contradiction is called out explicitly.

Nothing was flashed, no gadget was contacted, and no DFU signature was forged or
bypassed. Only verification **constants the firmware checks** are recorded (the
19637 token is already public in our docs).

## Provenance

| item | value |
|---|---|
| source | `https://api.smartobjectserver.com/api/hardware_products/MyCO2/firmware_releases/1.5` (GET, header `ACCEPT: application/json`) |
| container | base64 `data` → 30720-byte Nordic DFU zip, `sha1 89d3711a387448c1e6253cd88640b10ab269b215` (matches the JSON `sha1` field) |
| analysed binary | `Application.bin`, 30088 bytes, `sha256 c14a5edc441df65d…` |
| load address | **0x1B000** (Cortex-M Thumb, little-endian; vector table SP `0x20003F70`, reset `0x0001B0D5`; app linked above a SoftDevice ending at 0x1B000) |
| tool | Ghidra 12.2 headless, processor `ARM:LE:32:Cortex`, base 0x1B000 (project + scripts kept under `/home/paseo/Projects/myco2-fw-re/`, not in either repo) |

All addresses below are virtual (flash at 0x1B000, RAM at 0x20000000). Function
names are Ghidra's `FUN_<addr>` (Thumb entry = odd address − 1).

## How the GATT layer is wired

The app runs a small Sensirion BLE-library abstraction on top of the SoftDevice:

- **Service/characteristic registration.** `FUN_0001b640` (BLE init) builds the
  table, calling one registrar per service: `FUN_0001b954` (0x7000),
  `FUN_0001b914` (0x1234), `FUN_0001ba1c` (0x2234), `FUN_0001b894` (0x8000),
  `FUN_0001b838` (0x8100), and `FUN_0001c038` → `FUN_0001eab4` (0x180A DIS).
  Each registrar calls `FUN_0001bb30(ctx, svc_desc, svc_uuid16, 0, 0, write_cb)`
  (service add, SVC `sd_ble_gatts_service_add`) then `FUN_0001ba5c(ctx, char_desc)`
  per characteristic (SVC `sd_ble_gatts_characteristic_add`, 0xA2).
- **Characteristic descriptor** (0x1C bytes each, RAM, `.data`-initialised): `+0x00`
  user-description string pointer, `+0x04` 16-bit UUID, `+0x08` value pointer,
  `+0x0C` length, `+0x0E` read flag, `+0x0F` write flag, `+0x10` notify flag,
  `+0x12` **assigned value handle** (filled at runtime).
- **Event dispatch.** `FUN_0001bb98` iterates all registered services; on a
  `BLE_GATTS_EVT_WRITE` (event id **0x50**) it calls each service's write handler
  `(svc_ctx, written_handle, data_ptr, len, …)`. Each handler compares
  `written_handle` against its characteristics' value handles at `ctx+0x12`,
  `ctx+0x2E`, `ctx+0x4A`, … and acts.
- **Vendor UUID base.** All non-DIS UUIDs use the Sensirion 128-bit base
  `0000xxxx-b38d-4985-720e-0f993a68ee41` (registered via `sd_ble_uuid_vs_add`;
  five base templates in flash at 0x221F0–0x22230, 16-bit slot `0xFFFF`). DIS uses
  the standard Bluetooth base.
- **`.data` is stored compressed** (SEGGER-style LZ/RLE, decompressor
  `FUN_0001b548`, init table at 0x22494: `src 0x224B4 → dest 0x200021A8, 0x364
  bytes`). The descriptor contents below (UUIDs, flags, labels) were recovered by
  reproducing that decompression.

## Full service / characteristic table (everything the firmware registers)

UUID column is the 16-bit value on the Sensirion base unless noted. "App" =
exercised by MyAmbience / our integration per the owner's usage list; **"HIDDEN"**
= registered by firmware but **not** on that list → integration-feature candidate.

### Service 0x1234 — Humidity
| UUID | label (0x2901) | len | props | handler | app? |
|---|---|---|---|---|---|
| 0x1235 | `Humidity in %RH` | 4 | read, **notify** | none (read/notify only) | **HIDDEN** |

### Service 0x2234 — Temperature
| UUID | label | len | props | handler | app? |
|---|---|---|---|---|---|
| 0x2235 | `Temperature in °C` | 4 | read, **notify** | none | **HIDDEN** |

### Service 0x7000 — SCD4x sensor
| UUID | label | len | props | handler | app? |
|---|---|---|---|---|---|
| 0x7001 | `SCD4x CO2 value (ppm)` | 2 | read, **notify** | none | **HIDDEN** |
| 0x7002 | `SCD4x Feature Set` | 2 | read | none | **HIDDEN** |
| 0x7003 | `SCD4x Serial` | 4 | read | none | **HIDDEN** |
| **0x7004** | (none) | 4 | **write** | `FUN_0001c9dc` branch 1 | App (FRC) |
| 0x7005 | (none) | 4 | read, **write** | `FUN_0001c9dc` branch 2 | **HIDDEN** |
| 0x7006 | (none) | 2 | read | none | **HIDDEN** |

### Service 0x8000 — Data logger
| UUID | label | len | props | handler | app? |
|---|---|---|---|---|---|
| 0x8001 | `Logging Interval [ms]` | 4 | read, write | `FUN_0001c93c` @ +0x12 | App |
| 0x8002 | `Available Samples` | 2 | read | none | App (read) |
| 0x8003 | `Requested Samples` | 2 | read, write | `FUN_0001c93c` @ +0x4A | App |
| 0x8004 | `Data Transfer` | 20 | **notify** | start trigger @ +0x6A | App |

### Service 0x8100 — Settings
| UUID | label | len | props | handler | app? |
|---|---|---|---|---|---|
| **0x8101** | `LED Brightness` | 4 | read, write | `FUN_0001ca30` branch 1 | App (LED) |
| 0x8102 | (none) | 8 | **write** | `FUN_0001ca30` branch 2 | **HIDDEN** |
| 0x8110 | `Ping Minion` | 2 | **write** | `FUN_0001ca30` branch 3 | **HIDDEN** |

### Service 0x180A — Device Information (standard Bluetooth base)
Built by `FUN_0001c038` / `FUN_0001eab4`. Manufacturer Name (0x2A29) =
`"Sensirion AG"`; Model Number (0x2A24) = `"Sensirion MyCO2"`; Firmware Revision
(0x2A26) = `"1.5"`; Hardware Revision (0x2A27) = `"2"`; plus an FICR-derived
identifier, which the live table shows is **System ID (0x2A23)**. There is no
Serial Number String (0x2A25). App uses 0x2A24 / 0x2A26.

### GAP
Device name set to `"MyCO2"` (`FUN_0001c5b4`, SVC 0x7C =
`sd_ble_gap_device_name_set`). Live temperature / RH / CO₂ are also broadcast in
the Sensirion manufacturer-specific **advertisement** (the HA built-in Sensirion
BLE integration consumes this; the per-value GATT read/notify chars above are the
GATT-side equivalents, which the app does **not** use).

### Nordic DFU / STM32 reboot
- **Correction (2026-12-03):** the live GATT table *does* contain Nordic's
  **buttonless Secure DFU characteristic `8e400001-f315-4f60-9fb8-838830daea50`**
  (write + notify; Nordic's experimental buttonless service, used by the app's `nordic_dfu` plugin option `enableUnsafeExperimentalButtonlessServiceInSecureDfu`). The
  search below looked for `fe59` and `8ec9000x` (the bonded variant) only, so it
  missed it. Treat the application as exposing an in-app DFU-mode trigger;
  where it is registered in the image has not been located.
- `fe59` / `8ec9000x` themselves were not found in `Application.bin`; the DFU
  transport proper lives in the SoftDevice + Nordic bootloader.
- **`0000fe11-…` STM32WB reboot char is absent** (as expected — that path is the
  SHT43 demo board, not the nRF5x MyCO2). The app's STM32 reboot code is a
  different product's path (see [firmware-ota.md](firmware-ota.md)).

## The 19637 token is a generic write-confirmation gate, not FRC-specific

Decisive finding: the constant **19637 = 0x4CB5** (flash literals `DAT_0001ca2c`,
`DAT_0001cae8`, bytes `b5 4c`) gates **four** different writable characteristics,
not just forced recalibration. Any magic-gated write whose first `uint16` LE ≠
19637 is **accepted at ATT level (ACKed) and silently dropped** by the handler —
exactly the "ACKed but ignored" behaviour the owner observed. This resolves both
the LED and FRC questions.

### 0x8101 LED Brightness — the exact accepted write

Handler `FUN_0001ca30`, branch for `ctx+0x12` (= 0x8101 value handle),
`0x1CA42–0x1CA62`:

```
0001ca42  movs r2,#0x4          ; read 4 bytes of the write
0001ca48  bl   FUN_0001b198     ; memcpy(stack, data, 4)
0001ca4e  ldrb r0,[sp,#0x3]     ; r0 = data[3]  -> brightness value
0001ca50  ldrh r1,[sp,#0x0]     ; r1 = uint16 LE of data[0:2]  -> token
0001ca52  cmp  r1,r4            ; r4 = 19637 (0x4CB5)
0001ca54  bne  0001ca5a         ; token mismatch -> do NOT apply
0001ca56  bl   FUN_0001c708     ; apply brightness = data[3]
0001ca5a  bl   FUN_0001c6e4     ; read stored brightness back
0001ca62  bl   FUN_0001b87c     ; re-publish char value (= current brightness)
```

**Accepted LED write = exactly 4 bytes, write-with-response:**

| offset | bytes | meaning |
|---|---|---|
| 0–1 | `B5 4C` | `uint16` LE **19637** (0x4CB5) confirmation token — mandatory |
| 2 | `00` | ignored (don't-care; high byte of a notionally big-endian value) |
| 3 | `VV` | **brightness 0–255** (this single byte is what is applied) |

`FUN_0001c708(VV)` stores `VV` at the settings struct (`0x2000220C+4`), recomputes
the LED via `FUN_0001ce80` (uses a 3-byte colour at `+8`), and **persists to flash**
(`FUN_0001d69c`). On every write — valid or not — `FUN_0001b87c` re-publishes the
characteristic value as a 4-byte `uint32` LE whose byte 0 is the *current stored*
brightness, so a readback reflects whether the write actually took effect (this is
why the live wrong-format tests kept reading 128/255).

- **Read 0x8101** → `uint32` LE, brightness in byte 0 (`[VV,00,00,00]`).
- **Write 0x8101** → `B5 4C 00 VV` (token + brightness-in-last-byte).

> **Contradicts the app docs.** [protocol.md](protocol.md) ("normal unsigned
> brightness write … No private verification mechanism is used for LED operations")
> and [apk-blutter-findings.md](apk-blutter-findings.md) point 2 ("secured LED =
> single raw byte") are **wrong for firmware 1.5**. The secured LED write is *not*
> a bare 1-byte or plain 4-byte brightness; it **requires the 19637 token** and the
> brightness in byte 3. A bare `0x40` (1-byte) or `40 00 00 00` (4-byte LE) fails
> the `cmp r1,#19637` and is dropped — matching both live tests. The blutter
> true/false branch assignment was explicitly marked "inferred"; it was inverted.
> MyAmbience must be sending the token-prefixed form.

### 0x7004 Forced recalibration — the exact check

Handler `FUN_0001c9dc`, branch for `ctx+0x12` (= 0x7004 value handle),
`0x1C9EC–0x1CA00`:

```
0001c9ec  movs r2,#0x4          ; read 4 bytes
0001c9f2  bl   FUN_0001b198
0001c9f6  ldr  r0,[sp,#0x0]     ; r0 = uint32 LE of the 4 bytes
0001c9f8  uxth r1,r0            ; r1 = data[0:2]  -> token
0001c9fa  cmp  r1,r5            ; r5 = 19637 (0x4CB5)
0001c9fc  bne  0001ca04         ; mismatch -> drop (no recalibration, ACK only)
0001c9fe  lsrs r0,r0,#0x10      ; r0 = data[2:4] = ppm (uint16 LE)
0001ca00  bl   FUN_0001cb80     ; perform FRC with that ppm
```

**Accepted FRC write = 4 bytes: `uint16` LE 19637, then `uint16` LE reference ppm.**
`FUN_0001cb80(ppm)` writes the ppm into the SCD command struct (`0x200021E8+6`),
queues command code **1** (SCD4x `perform_forced_recalibration`) and schedules it
~500 ms later. **On token mismatch the whole branch is skipped: no recalibration
happens and the write is still ACKed.** This matches
[apk-blutter-findings.md](apk-blutter-findings.md) point 3 and
[protocol.md](protocol.md) exactly (`uint16 19637 + uint16 ppm`). FRC remains
irreversible → keep the integration's explicit-confirmation guard.

## Hidden characteristics (candidates the app does not expose)

Firmware-grounded handlers for everything not on the app-usage list:

### Sensor read/notify chars (no write handler)
- **0x7001 `SCD4x CO2 value (ppm)`** — `uint16`, read + **notify**. GATT-side live
  CO₂ (the integration currently reads CO₂ only from the advertisement).
- **0x2235 `Temperature in °C`** and **0x1235 `Humidity in %RH`** — `uint32` each,
  read + **notify**. GATT-side live T / RH.
- **0x7002 `SCD4x Feature Set`** (`uint16`, read), **0x7003 `SCD4x Serial`**
  (read), **0x7006** (`uint16`, read, unlabeled) — diagnostics. Subscribing to the
  notify chars (1235/2235/7001) would give a connection-based live feed without
  relying on advertisement parsing.

### 0x7005 — unlabeled SCD command (write, token-gated)
Handler `FUN_0001c9dc` branch 2 (`ctx+0x2E`): 4-byte write, first `uint16` LE must
be 19637; the remaining bytes are **ignored**. On a valid token it calls
`FUN_0001cba0`, which — only if the SCD state machine is in state 1 or 3 — queues
SCD command code **4** (~500 ms later). Exact SCD4x command (self-test / factory
reset / persist / single-shot) **unknown** from this image. Token-gated, irreversible
class → treat like FRC.

### 0x8102 — unlabeled settings/mode (write, token-gated)
Handler `FUN_0001ca30` branch 2 (`ctx+0x2E`): **8-byte** write. `data[0:2]` = token
(19637). The handler reverses `data[5]`, `data[6]`, `data[7]` into a 3-byte value:
- if all three are zero → `FUN_0001ce08` (clears settings flag `0x2000220C+1`,
  `FUN_0001d6dc`) = **disable**;
- otherwise → `FUN_0001c404(value)` (sets the flag, `FUN_0001d5f4`) = **enable with
  that 3-byte value**.

`data[2:5]` are unused. Purpose (likely an auto-dim / timed-display schedule) is
**unknown**; documented as a token-gated on/off setting carrying a 3-byte payload.

### 0x8110 `Ping Minion` (write, token-gated)
Handler `FUN_0001ca30` branch 3 (`ctx+0x4A`): **2-byte** write = the token only
(`uint16` LE 19637). On match, `FUN_0001c778` loads a fixed 3-byte value from flash
`0x22183` (`00 00 FF`, i.e. blue) into the settings struct, sets a 10-count, and
schedules `FUN_0001e1c8(…, 0x2000, 0)`. This "pings"/identifies a paired Sensirion
**AQ Minion** satellite (the MyCO2 can act as its hub). Not relevant to the current
integration scope, but a genuine hidden capability.

## Confirmation vs. the app understanding (owner goal #1)

| claim in app docs | firmware verdict |
|---|---|
| Logger chars 8001/8002/8003/8004, formats & flow | **Confirmed** (handler `FUN_0001c93c`): 8001 `uint32` ms (read/write), 8002 `uint16` available (read), 8003 `uint16` requested (read/write), 8004 20-byte notify; writing `0x01` to the transfer-trigger starts streaming. |
| FRC 7004 = `uint16 19637` + `uint16 ppm`, token checked, mismatch = no-op + ACK | **Confirmed exactly** (`FUN_0001c9dc`/`FUN_0001cb80`). |
| LED 8101 = plain unsigned brightness, no verification | **Refuted.** 8101 requires the 19637 token; brightness is byte 3 of a 4-byte write. Plain 1-byte/4-byte writes are ACKed and dropped. |
| DIS 2A24 model / 2A26 firmware used | **Confirmed**; firmware also exposes 2A29/2A27/serial. |
| No production firmware export / undocumented verification implemented in the integration | Still true of the *integration*; the firmware's own token mechanism is now documented above. |

## Live GATT table cross-check (2026-12-03)

The integration's debug log recorded the full characteristic list of the
household MyCO2 (F8:EA:DC:3C:67:35, firmware 1.5) on 2026-12-02 23:06. It
matches the decompiled table above exactly for services 0x1234, 0x2234, 0x7000,
0x8000 and 0x8100, including properties. The live table also contains the
standard GAP characteristics (0x2A00/0x2A01/0x2A04), DIS 0x2A29/0x2A24/0x2A27/
0x2A26/**0x2A23**, and the buttonless DFU characteristic noted above. No
0x6000/0x6001, 0x8120, 0x8130, 0x8171/0x8172 or battery service is present.

## Caveats

- Decompiler pseudocode + targeted disassembly; the four token-gated write formats
  (8101, 7004, 7005, 8110) are read directly from the Thumb (byte offsets are
  certain). SCD command codes 1/4 map to SCD4x operations by position; code 4's
  exact operation and 8102's purpose are marked **unknown**.
- `.data` descriptor contents were reconstructed by re-running the firmware's own
  decompressor (`FUN_0001b548`); UUIDs/labels/flags matched the service-add call
  sites and the embedded user-description strings, so they are high-confidence.
- Analysis only: no flashing, no device contact, no signature forgery/bypass, no
  redistribution of the image. The 19637 constant is already public in our docs.
