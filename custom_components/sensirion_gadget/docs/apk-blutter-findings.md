# MyAmbience APK Dart AOT analysis (blutter) — BLE settings writes, 2026-12-02

> **Superseded on the LED write (point 2).** The "secured LED = single 1-byte
> payload" conclusion was wrong: the blutter secured/plain branch (marked
> "inferred") was inverted. Firmware decompilation proved the accepted MyCO2 LED
> write is 4 bytes `B5 4C 00 VV` (19637 token + brightness in byte 3). The FRC
> finding (point 3) was confirmed. See
> [firmware-decompilation.md](firmware-decompilation.md) and
> [protocol.md](protocol.md). Kept as a record of the investigation.

Static analysis of MyAmbience Android 3.9.0 (134), XAPK SHA-256
`ddf3cbca4b04d9b0a7a56c66d970d7ec5b58311880ec892f8f269e00cdf81e3f`
(hash matches the copy analyzed earlier). Dart snapshot 3.12.2, arm64,
product, compressed pointers. Analyzed with blutter (Dart AOT symbol
recovery); no hardware contacted, no device state changed.

Toolchain was assembled in `/home/paseo/Projects/myam-re/` (zig 0.17.1 as
C++20 compiler, portable cmake/ninja, capstone 5.0.6, Debian 12 ICU 72 in a
user sysroot); blutter built from source — no prebuilt blutter binaries
exist upstream. Source XAPK is at `/tmp/myambience.xapk`; blutter output in
`/home/paseo/Projects/myam-re/out/` (asm/, pp.txt, objs.txt).

## Findings

1. **The app distinguishes plain vs secured LED settings per gadget type.**
   `Map<GadgetType, List<GadgetSetting>>` (pp.txt ~line 16024): the DIY
   "CO2" type gets plain `ledBrightness`; **"MyCO2" is the only type whose
   settings list contains `secredLedBrightness`** (plus a FRC entry). The
   string `secredLedBrightness` seen in earlier string analysis is the
   enum name of this secured setting.

2. **LED write format (characteristic `00008101-…-0f993a68ee41`, service
   8100), `GadgetController::setLedBrightness(this, value, secured)`**
   (asm/myambience/logic/ble/gadget_controller.dart, addr 0x81b4f4):
   - `secured == true` (MyCO2 path): payload is a **single byte**
     (Uint8List of length 1 via `setRange(0, 1, [value])`) containing the
     raw brightness value. The list scaffolding (`AllocateArray(2)` +
     growable list) is Dart internal; the resulting byte buffer is 1 byte.
   - `secured == false` (DIY path): payload is `encodeUInt32(value,
     Endian)` — a 4-byte value, which matches the DIY firmware's plain
     uint32 handling.
   - The write goes through `ConnectionLifetimeManager::write` with the
     characteristic/service UUID pair above.
   - This is consistent with the live test in README.md: a 4-byte write was
     GATT-acknowledged but ignored, and readback stayed 128/255 — the
     secured gadget expects a 1-byte payload.
   - Readback: `GadgetController::getLedBrightness` reads raw bytes and
     returns ByteData (4-byte value observed live); the repo layer maps
     value ↔ percentage (`_getLedValueForPercentage`, 0–255 scale).

   Confidence: high on the branch structure (explicit in the disassembly);
   the true/false branch assignment is inferred (the gadget that ignored a
   uint32 write must be the non-uint32 path). Worth one guarded live test
   with a 1-byte write before enabling the experimental number.

3. **FRC write format (characteristic `00007004-…`, service 7000),
   `GadgetController::setFrcValue`** (addr 0x81b618): the app writes
   **4 bytes = uint16 LE constant 19637 (0x4CB5) followed by uint16 LE
   measured reference ppm** (two `encodeUInt16` calls concatenated, the
   first with the literal `r1 = 19637`). The "Sensirion internal
   verification code" from the official BLE spec appears to be this fixed
   magic prefix, not a per-device secret. Static finding, not exercised
   against the device; forced recalibration remains irreversible, so the
   component's explicit-confirmation guard should stay.

## Caveats

- Recovered from Flutter AOT pseudocode; arguments are statically
  reconstructed, not runtime-traced.
- No APK/binaries or recovered values are committed here beyond this
  documentation; the XAPK stays in /tmp and blutter output outside the repo.
