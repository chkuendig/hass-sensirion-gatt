# MyAmbience app LED write path — static re-analysis (blutter), 2026-12-02

Re-done with fresh eyes after a prior one-byte claim failed live testing. Source:
MyAmbience Android 3.9.0 (134), XAPK SHA-256
`ddf3cbca4b04d9b0a7a56c66d970d7ec5b58311880ec892f8f269e00cdf81e3f`, arm64
`libapp.so` (Dart AOT 3.12.2, product, compressed pointers). Analyzed from the
existing blutter dump in `/home/paseo/Projects/myam-re/out/` (asm/, pp.txt). No
hardware contacted.

All addresses below are offsets inside `libapp.so` as emitted by blutter; quotes
are the actual instructions.

---

## TL;DR — the corrected answers

- **The household MyCO2 (firmware 1.5) uses the "secured" LED path, and the
  payload is 4 bytes, NOT 1 byte, and NOT a plain uint32 of the brightness.**
  The prior analysis had the branch assignment *and* the payload backwards.
- **Exact bytes written to characteristic `00008101-…` for brightness `V`
  (0–255):**

  ```
  [ 0xB5, 0x4C, 0x00, V ]
  ```

  i.e. `0xB54C` (= little-endian of the magic constant **19637 / 0x4CB5**,
  the same verification code used by FRC) followed by `V` as a 16-bit
  **big-endian** value (`0x00 V` because `V ≤ 255`).
  - 50 % → `V = 128 = 0x80` → `B5 4C 00 80`
  - 70 % → `V = 179 = 0xB3` → `B5 4C 00 B3`
- **This explains every live fact:** a plain 4-byte LE uint32 (`B3 00 00 00`)
  and a plain 1-byte write (`B3`) are both *wrong payloads*, so the firmware
  ACKs the GATT write but ignores it and the readback is unchanged. The app
  works because it sends the magic-prefixed form above.
- **Write type:** write **with response** (the app never sets
  `withoutResponse`; default is `false`). Matches the char advertising
  read+write only (no write-without-response).
- **No pre-write / handshake / subscribe** is required on the LED path. The app
  does a plain GATT read of `8101` to display the current value and a plain GATT
  write of `8101` to set it. There is **no settings-version characteristic
  (`81ff`), no debug characteristic (`81fe`), and no Nordic DFU (`fe59`)** in
  the app at all (searched the whole image).
- **Corrected FRC payload** (char `00007004-…`): `[ 0xB5, 0x4C, lo, hi ]` =
  `uint16_LE(19637)` ++ `uint16_LE(ppm)`. 4 bytes. (This part of the earlier
  analysis was correct.)

> If this contradicts the earlier "secured = 1 byte" conclusion: **yes, it
> contradicts it plainly.** The earlier doc (a) assigned `secured=true` to the
> 1-byte branch and `secured=false` to the uint32 branch — the reverse is true;
> and (b) missed the `add x1, x2, #0xb54c0000` that injects the 19637 magic into
> the uint32 branch, describing it as a plain brightness uint32. Both errors are
> corrected below with instruction-level evidence.

---

## 1. UI/slider → `GadgetSettingCubit::setLedBrightnessLevel` (0x6a042c)

Signature `setLedBrightnessLevel(this, percentage)` (`r2` = percentage).

### Scaling — `_getLedValueForPercentage` (0x6a090c)

```
0x6a0940: r0 = GadgetTypes.maxLedBrightness()     ; per-type max
0x6a0948: mul   x20, x19, x0                       ; percentage * max
0x6a094c: scvtf d0, x20
0x6a0950: d1 = 100.0
0x6a0954: fdiv  d2, d0, d1                          ; (percentage*max)/100
0x6a0964: CallRuntime_LibcRound(double)             ; round()
```

So `value = round(percentage * maxLedBrightness / 100)`.

`maxLedBrightness` comes from a per-`GadgetType` table (pp.txt `[pp+0x268c0]
Map<GadgetType,int>`): **MyCO2 (`GadgetType@8f62c1`) = `0xff` = 255**; the DIY
types "AQ Minion"/"CO2"/"O3" = `0x50` = 80; all others 0.

Check against live facts (max = 255): 50 % → round(127.5) = **128**; 70 % →
round(178.5) = **179**. Matches the app display exactly.

### The second/bool argument

`setLedBrightnessLevel` computes `percentage > 0` into a bool at
`0x6a04ac–0x6a04b8` (`cmp x0,#0; csel … gt`) but that bool is used only for the
state-emit/analytics bookkeeping. The value actually sent downstream is the
rounded `value` from `_getLedValueForPercentage`. The call is:

```
0x6a04ec: mov x3, x0                               ; x3 = value
0x6a04f4: r0 = setLedBrightness()                   ; GadgetsRepo::setLedBrightness
```

i.e. `GadgetsRepo::setLedBrightness(repo, gadget, value)`. (A 4th register
`r4=percentage` is loaded at `0x6a04d4` but the repo's SetupParameters only binds
3 params — it is not consumed.)

---

## 2. `GadgetsRepo::setLedBrightness` (0x6a07d8) — origin of the 3rd param

`setLedBrightness(this, gadget, value)`. It builds a settings controller and then
dynamically dispatches to the BLE controller with a **third argument computed
from a settings-set membership test**:

```
0x6a08a0: r0 = GadgetTypes.gadgetSettings()         ; List<GadgetSetting> for this type
0x6a08b8: r2 = Instance_GadgetSetting@8f6521         ; == "secredLedBrightness"
0x6a08c0: GDT[…]()                                   ; settings.contains(secredLedBrightness) -> bool
0x6a08d0: x1 = controller
0x6a08e4: x2 = value
          x3 = (the contains-result bool)
0x6a08e8: GDT[…]()                                   ; -> GadgetController::setLedBrightness(value, secured)
```

`GadgetSetting@8f6521` is the enum member **`secredLedBrightness`** (pp.txt
`[pp+0x26788]`, `_Enum.index=2`). So:

> **`secured = gadgetSettings.contains(secredLedBrightness)`**

Per-type settings lists (pp.txt `[pp+0x12c10] Map<GadgetType,List<GadgetSetting>>`):

- **MyCO2 (`@8f62c1`)** → `[loggingInterval, secredLedBrightness, frcSetter]`
  → **`secured = true`**.
- DIY "AQ Minion"/"CO2"/"O3" → `[loggingInterval, ledBrightness]` (plain
  `ledBrightness`, not the secured one) → **`secured = false`**.

---

## 3. `GadgetController::setLedBrightness` (0x81b4f4) — both branches resolved

`setLedBrightness(this, value, secured)` with `value` passed **unboxed** in `r2`
(confirmed by the box at `0x81b560 sbfiz` in the other branch) and `secured` (a
Dart bool) in `r3`.

```
0x81b524: ldur x0, [fp,#-0x20]        ; x0 = secured (bool)
0x81b528: tbnz w0, #4, #0x81b558      ; branch on bit 4
```

### Branch-direction proof (which bool goes where)

In this snapshot the bool constants are (seen e.g. at `0x6a0470`/`0x6a0478` and
`0x63df08`):

```
true  = NULL + 0x20
false = NULL + 0x30
```

Dart objects are ≥16-byte aligned, so NULL's bits 0–3 are 0 and adding 0x20 vs
0x30 differs only in **bit 4**: `true` → bit4 = 0, `false` → bit4 = 1. Therefore
`tbnz w0,#4` (branch-if-bit4-set) **branches when `secured == false`** and
**falls through when `secured == true`**.

- **`secured == true` (MyCO2) → fall-through `0x81b52c` → the encodeUInt32 /
  magic branch (4 bytes).**
- **`secured == false` (DIY) → branch target `0x81b558` → the 1-byte branch.**

This is corroborated three ways: (a) the bit math above; (b) semantics — the
setting is literally named *secured* and this branch carries the 19637
verification magic; (c) the live test — a plain 1-byte write failed, so MyCO2
cannot be the 1-byte branch.

### Branch A — `secured == true` (MyCO2), fall-through 0x81b52c → **4 bytes**

```
0x81b52c: ldur x2, [fp,#-0x18]              ; x2 = value (unboxed)
0x81b530: r17 = 3041656832 (0xb54c0000)
0x81b534: add  x1, x2, x17                  ; x1 = value + 0xB54C0000
0x81b538: r16 = Instance_Endian  [pp+0x2a800] Endian@8f3e51   ; (= Endian.big, see below)
0x81b540: str  x16, [SP]                     ; endianess arg
0x81b544: r4 = const [0,0x2,0x1,0x1,"endianess",0x1,null]
0x81b54c: r0 = encodeUInt32()               ; utils.dart 0x81b304
0x81b550: mov x5, x0                         ; x5 = 4-byte payload
0x81b554: b   #0x81b5d8                       ; -> write
```

`0xB54C0000 = byteswap16(19637) << 16`. Since `value ≤ 255` there is no overlap,
so the uint32 passed to `encodeUInt32` is `0xB54C_00VV`. Encoded **big-endian**
(see §4) the bytes are:

```
[ 0xB5, 0x4C, 0x00, V ]
```

Note `0xB5 0x4C` is byte-identical to the FRC magic prefix
(`uint16_LE(19637)`), and `0x00 V` is `V` as a 16-bit big-endian field.

### Branch B — `secured == false` (DIY), branch target 0x81b558 → **1 byte**

```
0x81b558: ldur x2, [fp,#-0x18]        ; value (unboxed)
0x81b560: BoxInt64Instr(r2)            ; box value
0x81b580: AllocateArray()  (len 1)
0x81b598: AllocateGrowableArray() <int>
0x81b5b0: StoreField list.length = Smi(1)       ; growable list = [value]
0x81b5b4: AllocateUint8Array()  r4 = Smi(2) -> length 1
0x81b5c0: r2=0; r3=1; r6=0
0x81b5d0: _slowSetRange()              ; uint8[0..1) = list[0..1)
```

Result: a **1-byte** `Uint8List = [ value & 0xFF ]` (value here ≤ 80 for DIY
types). This is the simple plain-brightness write used by the DIY
arduino-ble-gadget firmware — *not* what MyCO2 uses.

### Common tail — the actual write (both branches)

```
0x81b5e4: r2 = "00008101-b38d-4985-720e-0f993a68ee41"   ; characteristic
0x81b5ec: r3 = "00008100-b38d-4985-720e-0f993a68ee41"   ; service
0x81b5f4: r4 = const [0,0x4,0,0x4,null]                  ; 4 positional args
0x81b5f8: r0 = write()                                   ; ConnectionLifetimeManager::write
```

4 positional args → the `{withoutResponse}` named default (`false`) applies.

---

## 4. `encodeUInt32` (0x81b304) and `encodeUInt16` (0x7e178c)

**`encodeUInt16(v)`** — no endian parameter. Allocates a **2-byte** Uint8List
(`r4 = Smi(2)` at `0x7e17a8`) and stores `v` with a native `strh` (`0x7e1800`),
i.e. **little-endian, 2 bytes** = `[ v&0xff, (v>>8)&0xff ]`.

**`encodeUInt32(v, {endianess = Endian.little})`** — allocates a **4-byte**
Uint8List (`r4 = Smi(4)` at `0x81b360`). Default endianess object is
`Endian@8f3e41` (`0x81b348`).

```
0x81b3ac: r16 = Endian@8f3e41          ; compare endianess against this
0x81b3b4: cmp w2, w16
0x81b3b8: b.ne #0x81b3c4                ; if different -> byte-swap branch
0x81b3bc: (equal) store v raw via str w2  ; native little-endian
0x81b3c4: (different) bswap32(v) then str  ; => big-endian on the wire
```

**Which Endian is which** (pp.txt `[pp+0x2a7f8]`/`[pp+0x2a800]`): the `Endian`
class has one bool field `_littleEndian`:

```
Endian@8f3e41 : { off_8: true  }    => Endian.little   (encodeUInt32 default)
Endian@8f3e51 : { off_8: false }    => Endian.big
```

`setLedBrightness` passes `Endian@8f3e51` = **`Endian.big`**, which differs from
the default, so the **byte-swap branch runs → big-endian 4 bytes**. Hence
`encodeUInt32(0xB54C00VV, Endian.big) = [0xB5,0x4C,0x00,V]`. ✔

---

## 5. Write transport — `ConnectionLifetimeManager::write` (0x63deb4) → adapter (0x63fe0c) → `BleCharacteristicExtension.write` (0x63fea4)

- `ConnectionLifetimeManager::write(this, char, service, data,
  {withoutResponse=false})` (SetupParameters at `0x63dec0`). LED and FRC both
  call it with 4 positional args, so **`withoutResponse = false`**.
- `UniversalBleDeviceAdapter::write` (`0x63fe0c`) resolves the characteristic and
  calls the extension; it toggles the bool once (`0x63fe7c eor x3, x0, #0x10`).
- `BleCharacteristicExtension.write` (`0x63fea4`) **copies the payload verbatim**
  into a fresh `Uint8List` and forwards it. The block the task flagged at
  `0x63ff98–0x640028` is a `memmove`/byte-copy loop (the `tbz w3,#4/#3/#2/#1`
  cascade copies 8/4/2/1-byte chunks), **not** a characteristic-property test —
  the payload is unchanged, same length. It then toggles the bool back
  (`0x640084 eor x6, x0, #0x10`) and calls `UniversalBle::write(deviceId,
  service, char, data, property)`.

Net of the two `eor #0x10` toggles: the original `withoutResponse = false`
reaches the platform channel → **write with response**. There is **no
MTU/chunking logic in the app** for these payloads; the `cmp #0x800` at
`0x63ff58` only selects a fast vs. slow copy path. Any GATT fragmentation is left
to the OS, and is moot for ≤4-byte payloads.

So the exact 4 bytes computed in §3 are the exact 4 bytes handed to the platform
BLE write, with response.

---

## 6. FRC re-verification — `GadgetController::setFrcValue` (0x81b618)

```
0x81b650: r1 = 19637 (0x4CB5)
0x81b654: r0 = encodeUInt16()          ; -> [0xB5,0x4C]  (LE)
0x81b660: r0 = encodeUInt16()          ; arg r1 = the ppm reference -> [lo,hi] (LE)
0x81b670: _GrowableList._ofEfficientLengthIterable + 0x81b680 addAll   ; concat
0x81b6b8: AllocateUint8Array + 0x81b6d4 _slowSetRange                   ; -> Uint8List
0x81b6e8: r2 = "00007004-b38d-4985-720e-0f993a68ee41"   ; char
0x81b6f0: r3 = "00007000-b38d-4985-720e-0f993a68ee41"   ; service
0x81b6fc: r0 = write()                  ; 4 positional args -> with response
```

Payload = **`uint16_LE(19637)` ++ `uint16_LE(ppm)` = `[0xB5,0x4C, ppm&0xff,
(ppm>>8)&0xff]`**, 4 bytes, write-with-response. The constant `19637` is the
fixed "manufacturer verification code", identical to the LED secured prefix — it
is a fixed magic, not a per-device secret. `GadgetSettingCubit` supplies the
`ppm` as the independently-measured reference. FRC remains irreversible; keep the
component's explicit-confirmation guard.

---

## 7. Pre-write / protocol / state machine

- **LED (`8101`)**: `getLedBrightness` (`0x81b4f4`→ read at `0x81ca38`) is a plain
  `read`; `setLedBrightness` is a plain `write`. No subscribe/notify on `8101`,
  no settings-version write, no read-before-write requirement in the code. The
  value characteristic is independent.
- The only session-level steps are the generic connect → discover services →
  (optional `requestMtu`) handled by `ConnectionLifetimeManager`; there is no
  per-setting handshake.
- **There is no `81ff` (settings version) and no `81fe` (debug) characteristic in
  the app** — searched the entire image (`grep 000081ff|000081fe` → none; the
  only `81xx` chars present are `8100/8101/8120/8130/8171/8172`). The firmware
  may expose such characteristics, but the app never touches them, so they are
  not part of the write protocol the app relies on.

---

## 8. Complete GATT characteristic cross-reference (every char the app touches)

Service/char base for Sensirion custom UUIDs is `…-b38d-4985-720e-0f993a68ee41`
(shown as the 16-bit short form below). Op = how the *app* uses it (R=read,
W=write with response, S=subscribe/notify). Code locations are in
`asm/myambience/logic/ble/`.

### MyCO2 / modern "Gadget" protocol (`gadget_controller.dart`)

| Char | Service | Op | Used by gadget types | App payload / format | Evidence |
|------|---------|----|----------------------|----------------------|----------|
| `8101` | `8100` | R/W | MyCO2 (secured); AQ Minion/CO2/O3 (plain) | **Secured (MyCO2):** 4 B `[B5 4C 00 V]` = magic19637(LE)+V(uint16 BE). **Plain (DIY):** 1 B `[V]`. `V=round(pct·max/100)`, max=255 (MyCO2) / 80 (DIY). | set `0x81b4f4`, get `0x81ca28` |
| `8120` | `8100` | R/W | SHT43 DB (customGadgetName) | ASCII bytes of the name (`AsciiCodec.encode`) | get `0x68d344`, set `0x68f51c` |
| `8130` | `8100` | R/W | SHT43 DB, and any type exposing advertise | 1 B boolean (0/1) advertise-sensor-data switch | set `0x81b820`, get `0x81cf88` |
| `8171` | `8100` | R/W | Wi-Fi-capable gadgets (SSID) | string credential bytes (SSID) | get `0x81b888`, set `0x81b1f0` |
| `8172` | `8100` | W | Wi-Fi-capable gadgets (password) | string credential bytes (password) | set `0x81b230` |
| `7004` | `7000` | W | MyCO2 (frcSetter) | 4 B `[B5 4C lo hi]` = magic19637(LE)+ppm(LE) — forced recalibration | `0x81b6e8` |
| `6001` | `6000` | R | all modern gadgets | serial number (bytes→string) | `0x81bfd0` |
| `2a26` | `180a` | R | all | firmware revision string (standard Device Information) | `0x81ccf0` |

### Data logger (`data_download/download_controller.dart`, service `8000`)

| Char | Service | Op | Format | Evidence |
|------|---------|----|--------|----------|
| `8001` | `8000` | R/W | logging interval, `encodeUInt32` LE (4 B, ms) | getLoggingInterval `0x7e18f8`, setLoggingInterval `0x81b29c` |
| `8002` | `8000` | R | available sample count | getSampleCount `0x7e1a20` |
| `8003` | `8000` | W | sample-request / download command, `encodeUInt16` LE (2 B) | writeSampleRequest `0x7e1700` |
| `8004` | `8000` | S | sample data stream (notifications) | startDataDownloadStream `0x7db000` (`subscribe`) |

### STM32WB firmware OTA (`gadget_controller.dart` + `stm32_ota_controller.dart`)

| Char | Service | Op | Role | Evidence |
|------|---------|----|------|----------|
| `fe11` | `e6686821-f5b0-417f-aa27-89d1a1ae5425` | W | reboot gadget into OTA/bootloader mode (SHT43/STM32WB path) | `rebootStm32wbDeviceToOtaMode` `0x…fe11` |
| `fe22` | `fe20` (`cc7a-482a-…`) | W | OTA base-address / control writes | stm32_ota `0x…` |
| `fe23` | `fe20` | S | OTA event/confirmation indications | stm32_ota `subscribe` |
| `fe24` | `fe20` | W | OTA image data transfer | stm32_ota `0x…` |

### Legacy Sensirion SmartGadget (SHT3x) family (`legacy_controller.dart`)

| Char | Service | Op | Role |
|------|---------|----|------|
| `1235` | `1234` | S | humidity notifications (`SignalType` "RH", closure `0x7ddb24`) |
| `2235` | `2234` | S | temperature notifications (`SignalType` "T", closure `0x7ddb48`) |
| `f235` | `f234` | W | sync current time |
| `f236` | `f234` | R/W | oldest-sample timestamp (ms) |
| `f237` | `f234` | R/W | newest-sample timestamp (ms) |
| `f238` | `f234` | W | start logger download |
| `f239` | `f234` | R/W | logger interval |
| `2a19` | `180f` | R | battery level (standard Battery Service) |
| `2a26` | `180a` | R | firmware revision (standard Device Information) |

### SmartOrthopedics (`services/data_service/smart_orthopedics_service.dart`)

| Char | Service | Op | Role |
|------|---------|----|------|
| `a001` | `a000` | (R/S) | SensiOrtho data (separate product line; not a Sensirion env gadget) |

### Gadget type ↔ settings ↔ LED max (from pp.txt pools)

| GadgetType | Name | Settings list | LED max |
|------------|------|---------------|---------|
| `@8f62c1` | **MyCO2** | loggingInterval, **secredLedBrightness**, frcSetter | 255 |
| `@8f6301` | AQ Minion | loggingInterval, ledBrightness | 80 |
| `@8f62e1` | CO2 | loggingInterval, ledBrightness | 80 |
| `@8f6241` | O3 | loggingInterval, ledBrightness | 80 |
| `@8f6261` | SHT43 DB | certificateRetrieval, batteryLevel, customGadgetName, loggingInterval, advertiseSensorDataSwitch | 0 |
| `@8f6281` | SHT40 Gadget | loggingInterval, batteryLevel | 0 |
| `@8f6201` | Smart Humigadget | loggingInterval, batteryLevel | 0 |
| `@8f62a1` | SmartGadget | loggingInterval | 0 |
| `@8f61e1` | sensi | loggingInterval | 0 |
| `@8f61c1` | S | loggingInterval | 0 |
| `@8f6221` | EnviG | (none) | 0 |
| `@8f61a1` | SensiOrtho | (none) | 0 |
| `@8f6181` | UNKNOWN | (none) | 0 |

---

## 9. Discovered-but-unused / negative findings

- **`81ff` (settings version) and `81fe` (debug): absent from the app.** If the
  firmware exposes them, the app ignores them. Nothing in the write path depends
  on a version read.
- **Nordic DFU `fe59`: absent.** The app's firmware-update path is the
  STMicro STM32WB OTA service (`fe20`, with the `fe11` reboot char on the
  `e6686821-…` service), not Nordic buttonless DFU.
- The app gates most writes behind capability probes
  (`UniversalBleDeviceAdapter::hasCharacteristic`,
  `GadgetController::getSupportedGadgetSettings` which maps discovered UUIDs →
  settings via pp.txt `[pp+0x148f8] Map<String,GadgetSetting>`). The UUID→setting
  discovery map only lists `8101→ledBrightness`, `8171→wifiSSID`,
  `8172→wifiPWD`, `7004→frcSetter`, `8120→customGadgetName`; `8130`, the logger
  chars (`8001–8004`) and device-info/serial are accessed directly rather than
  via that map. I did not find a characteristic the app discovers and then never
  uses; capability is instead resolved per gadget type.

---

## 10. Reconciliation with firmware 1.5 and the live GATT table (2026-12-03)

Cross-checked against [firmware-decompilation.md](firmware-decompilation.md) and
the characteristic list the integration logged from the household MyCO2
(F8:EA:DC:3C:67:35, firmware 1.5) on 2026-12-02:

- **LED `8101` and FRC `7004` payloads: confirmed** by the firmware handlers, and
  the LED write `B5 4C 00 VV` is confirmed on hardware (readback matched).
- **Not present on MyCO2:** `6000/6001` (serial), `8120`, `8130`, `8171`, `8172`,
  and battery `180f`. The "MyCO2 / modern Gadget protocol" table in §8 lists what
  the shared `GadgetController` code can touch across gadget types; on MyCO2
  only `8101`, `7004`, `2a26` (plus the logger) exist. MyCO2's Device Information
  carries `2a23` System ID (FICR-derived) but no `2a25` serial string.
- **Legacy T/RH services:** an earlier revision of this table swapped them;
  `1234/1235` is humidity and `2234/2235` is temperature, in the app and in the
  firmware labels. MyCO2 1.5 registers both (read + notify).
- **MCU:** MyCO2 is a Nordic nRF5x. The app's STM32WB OTA path (`fe11`, `fe20`)
  belongs to the SHT43 demo board. MyCO2 does expose Nordic's experimental
  buttonless DFU characteristic `8e400001-f315-4f60-9fb8-838830daea50`; the app
  touches it only indirectly, through the `nordic_dfu` plugin's experimental
  buttonless option (see [firmware-ota.md](firmware-ota.md)).
- **Firmware-only characteristics** the app never touches: `7001` CO₂, `7002`
  feature set, `7003` SCD4x serial, `7005` (token-gated SCD command), `7006`,
  `8102` (token-gated 8-byte mode), `8110` "Ping Minion".

## Caveats & explicit unknowns

- `value` for MyCO2 is always ≤ 255, so byte[2] of the LED payload is always
  `0x00`. If the firmware ever accepted a 16-bit brightness, the big-endian
  high byte would live there — untested, out of the app's range.
- The Wi-Fi SSID/PWD payloads (`8171`/`8172`) are string-credential bytes; I did
  not fully decode the exact codec (ASCII vs UTF-8) as it is irrelevant to the
  MyCO2 integration — **medium confidence** on "string bytes", not exercised.
- Everything is reconstructed from AOT pseudocode; arguments are statically
  traced, not runtime-captured. The LED and FRC payload byte layouts are
  **high confidence** (instruction-level, cross-checked against the live
  50 %→128 / 70 %→179 facts). The `secured` branch assignment is **high
  confidence** (bit math + naming + live failure all agree).
- No APK bytes, firmware or secrets are committed here; the XAPK stays in `/tmp`
  and the blutter output stays outside the repo.
