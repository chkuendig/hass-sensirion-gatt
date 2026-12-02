# Sensirion CO₂ Gadget Controls (MyCO2 / SCD4x)

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Companion integration for **production** MyCO2 USB gadgets. Keep the built-in
`sensirion_ble` integration: live temperature, humidity and CO₂ continue to use
connectionless advertisements. Home Assistant 2026.11 gives each config entry
its own device card, so controls are under **MyCO2 XXXX controls**.

Setup: install as `custom_components/sensirion_gadget`, restart HA, then add
**Sensirion CO₂ Gadget Controls** from Bluetooth discovery or from Add
integration. Requires a connectable Bluetooth adapter or ESPHome proxy.
No persistent BLE connection, no automatic repeated polling. Use **Refresh
gadget settings** after any change in MyAmbience.

Protocol details and the reverse-engineering provenance for the write
formats live in [docs/protocol.md](docs/protocol.md) and
[docs/myambience-analysis.md](docs/myambience-analysis.md).

## Functions

- Detect the GATT services, show the firmware, logging interval and number
  of stored samples. Unknown settings encodings are not presented as values.
- **LED light** (`light.*`): the gadget's status LED as a brightness light,
  so status and control are exposed like any other light and can be exported
  to Apple Home through the HomeKit integration. Brightness is written in the
  MyCO2 one-byte secured format; the actual readback decides the reported
  state, and a rejected write fails loudly instead of pretending success.
- **Download logged history** button, or the admin action
  `sensirion_gadget.download_history` with a controls-device target and optional
  sample limit. The button defaults to gap-aware partial exports and posts a
  persistent Home Assistant notification with the result and file path. The
  service action defaults to strict complete-only downloads; enable
  `allow_partial` on the action to retain valid samples when packets drop.
  CSV files are stored in the private HA configuration directory
  `sensirion_gadget_history/`; the last-download sensor reports path, count,
  and time range. The export does not open a phone download prompt.
  Downloads also merge into a durable, deduplicated archive and publish
  separate hourly Recorder statistics (see below). Packet order, count,
  and supported sample layouts are
  checked before creating a CSV. Incomplete CSV filenames are marked
  `_partial`; the expected/received/missing counts are reported, and missing
  timestamps remain gaps.
- **Change logging interval** admin action. Specify seconds from the app's
  supported intervals and confirm onboard history deletion. Download first.
  A same-value request doesn't write. The integration never changes intervals
  automatically.
- **Forced recalibration** stays an admin service action — deliberately not a
  UI field, because it is irreversible. It submits one request using a
  measured, stable CO₂ reference after at least three minutes of operation
  and an explicit verification prefix; the integration embeds no
  manufacturer value (the prefix MyAmbience writes is documented in
  docs/protocol.md). A BLE acknowledgement is not proof of a successful
  calibration.
- Device names in MyAmbience are local to the phone, as the app indicates.
  Rename the HA device locally; no remote GAP name writes or firmware updates
  are implemented.

## Logged history in Home Assistant

Each gadget has a private SQLite archive in the same directory as its CSVs.
Existing CSVs are imported automatically at setup; each subsequent download
adds unique samples and fills gaps. To account for the gadget's relative
clock, the archive uses a per-interval canonical sample grid, aligns nearby
downloads by exact overlapping temperature/humidity/CO₂ values, and rejects
conflicting imports rather than overwriting measurements. Original CSVs
remain unchanged. Raw timestamps are retained alongside the canonical
timestamps. Logger intervals on legacy CSVs are inferred from timestamp
spacing; new downloads use the interval in the BLE header.

The **Archived samples** diagnostic sensor reports unique readings, duplicates
in newly processed CSVs, any conflicts, time range, and the external
statistic IDs. The integration publishes hourly minimum, maximum and mean
from the archived measurements through Recorder's external-statistics API
(`sensirion_gadget:<mac>_temperature`,
`sensirion_gadget:<mac>_humidity`,
`sensirion_gadget:<mac>_carbon_dioxide`). The same statistic ID and hour
are updated on later downloads, so gaps can be filled without duplicate
hours. These are not the live sensor entities' state history. Hourly
statistics are retained by HA long-term; the archive preserves individual
samples at their original logging resolution. No missing readings are
fabricated.

To graph the samples with HA's Statistics graph card, use the external
statistic IDs shown under Archived samples. For MyCO2 6735, for example:

```yaml
type: statistics-graph
title: Logged CO2
entities:
  - sensirion_gadget:f8eadc3c6735_carbon_dioxide
period: hour
days_to_show: 7
stat_types:
  - min
  - mean
  - max
```

## References

- [Protocol reference](docs/protocol.md) — UUIDs, write formats, history layout
- [MyAmbience analysis](docs/myambience-analysis.md) — app capability map and RE provenance
- [Sensirion BLE services and sample formats](https://sensirion.github.io/ble-services/)
- [Reference firmware](https://github.com/Sensirion/arduino-ble-gadget):
  `src/Download.cpp`, `src/DataProvider.cpp`, `src/IBLELibraryWrapper.h`
- [MyAmbience manual](https://github.com/Sensirion/myAmbienceManual)
- [Independent production-device observations](https://github.com/jwinarske/bluez_native/blob/main/example/sensirion_gadget.dart)

The DIY reference firmware's FRC request and production MyCO2 verification
requirements differ; do not treat DIY firmware as an authorization mechanism
for the production device. The BLE services YAML has a typo duplicating 8003
for data notifications; reference firmware and older vendor PDF use 8004.
