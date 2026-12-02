# Sensirion CO₂ Gadget Controls

Companion integration for production MyCO2 SCD4x gadgets; existing
`sensirion_ble` live entities continue unchanged. Requires Home Assistant
2026.11.3 or later and a connectable Bluetooth adapter or ESPHome proxy.

Install through Home Assistant Marketplace and add the integration from
Settings → Devices & services. The controls device has its own config entry.

## Entities and actions

- **LED**: a brightness-capable light with actual GATT readback, compatible with
  HomeKit Bridge. If a write is rejected, the operation reports an error.
- **Firmware version**, **Logging interval**, **Stored samples**: diagnostics,
  refreshed with **Refresh gadget settings**.
- **Download logged history**: fetches logger data, retaining correctly timed
  received samples. Complete and partial exports are distinguished.
- **Last history download**, **Archived samples**: report export information and
  the deduplicated archive count, time range and statistic IDs.
- `sensirion_gadget.download_history`: administrator action; optional maximum
  sample count and opt-in partial mode (strict by default).
- `sensirion_gadget.set_logging_interval`: explicit confirmation required
  because a change erases device history. Download data first.
- `sensirion_gadget.recalibrate`: administrator action requiring a stable,
  independently measured reference and a manufacturer-provided authorization
  value. There is no embedded/default verification value. Use MyAmbience until
  Sensirion supplies a supported value. The write is not automatically retried,
  and a successful BLE acknowledgement is not proof of successful calibration.

## History and graphs

Exports are private CSV files, stored in `/config/sensirion_gadget_history/`.
Individual readings are also merged into a SQLite archive outside the
integration directory, so Marketplace updates preserve them. The archive aligns
logging intervals and checks overlapping sample values. Conflicting files remain
available as raw CSVs, rather than overwriting measurements. Repeated downloads
fill gaps and do not double-count matching samples.

Hourly minimum, maximum, and mean are published through the supported Recorder
external-statistics API under separate IDs, and later downloads update those
same hours. Standard live-sensor states and statistics are not overwritten.
The source file and metadata make incomplete imports visible.

Use a Statistics graph card for each signal. For example, for a gadget with
Bluetooth address `AA:BB:CC:DD:EE:FF`:

```yaml
type: statistics-graph
title: Logged CO2
entities:
  - sensirion_gadget:aabbccddeeff_carbon_dioxide
period: hour
days_to_show: 7
stat_types:
  - min
  - mean
  - max
```

Temperature and humidity use the corresponding suffixes `_temperature` and
`_humidity`. The **Archived samples** sensor lists the exact IDs.

See [protocol notes](docs/protocol.md) and [MyAmbience manual](https://github.com/Sensirion/myAmbienceManual).
