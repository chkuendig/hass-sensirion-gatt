# Sensirion GATT

![Sensirion](logo.png)

A companion to Home Assistant's built-in [Sensirion BLE](https://www.home-assistant.io/integrations/sensirion_ble/) integration. Sensirion BLE passively reads live CO₂, temperature and humidity from the gadgets' Bluetooth advertisements. **Sensirion GATT** connects to the gadget (GATT) for what advertisements cannot carry: settings, the status LED and the onboard logger history. Keep Sensirion BLE installed for live readings; the two integrations stay independent.

## Supported devices

The same devices that Sensirion BLE lists:

| Device | Status |
|---|---|
| [Sensirion MyCO2 Gadget](https://sensirion.com/products/catalog/SCD4x-CO2-Gadget/) (SCD4x) | **Tested** (firmware 1.5) |
| [Sensirion SHT4x Smart Gadget](https://www.sensirion.com/products/catalog/SHT4x-Smart-Gadget) | Untested |
| [Sensirion SHT31 Smart Gadget](https://developer.sensirion.com/archive/platforms/sht31-smart-gadget-development-kit/) | Untested |

MyCO2 is discovered automatically. The untested gadgets can be added manually and only get the features whose characteristics they expose:

| Feature | MyCO2 | SHT4x / SHT31 (untested) |
|---|---|---|
| Firmware, hardware revision and model | ✓ | Expected (standard Device Information) |
| Status LED light entity | ✓ | No LED |
| Logging interval and stored-sample count | ✓ | Possibly (MyAmbience treats SHT4x gadgets as loggers) |
| Download logged history | ✓ | Not expected: only MyCO2's CO₂ sample formats are decoded |
| Forced CO₂ recalibration | ✓ | No CO₂ sensor |

The SHT31 Smart Gadget uses Sensirion's older SmartGadget GATT layout, so most features are unlikely to apply to it. Reports from owners of either gadget are welcome.

## Features

- A brightness-capable status LED light entity, suitable for HomeKit Bridge. Writes are verified by reading the value back.
- Firmware, hardware revision and model in the device registry; logging interval and stored sample count as diagnostics.
- Download recorded measurements into private CSV files.
- Merge repeated and partial downloads into a durable, deduplicated archive.
- Publish separate hourly minimum, mean, and maximum measurements to Home Assistant Recorder's long-term statistics.
- Change the onboard logging interval with explicit confirmation of history deletion.
- Forced recalibration through a separately supplied manufacturer authorization value and a stable, independently measured CO₂ reference. Use MyAmbience unless Sensirion has provided a supported authorization value.

The integration makes short-lived BLE connections through a local Bluetooth adapter or connectable ESPHome proxy. A strong signal is important for history transfers. Incomplete transfers are labelled, with sample gaps retained rather than fabricated.

### What MyCO2 offers beyond this integration

The MyCO2 1.5 firmware also exposes characteristics that are deliberately left out (details in the [firmware notes](custom_components/sensirion_gatt/docs/firmware-decompilation.md)):

- Live CO₂, temperature and humidity as readable/notifying characteristics. Sensirion BLE already delivers these without a connection.
- Three undocumented write commands gated by the same confirmation token as the LED and recalibration: an SCD4x sensor command, a settings mode and "Ping Minion" for a paired AQ Minion. Their effects are unknown or irreversible.
- A Nordic buttonless firmware-update (DFU) trigger.

<!-- ha-marketplace:exclude-start -->
## Installation via Home Assistant Marketplace

[![Open the repository in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=chkuendig&repository=hass-sensirion-gadget&category=integration)

Requires Home Assistant 2026.11.3 or later. Open the link above or **Settings → Marketplace → Add from link**, select the repository, then install the integration. Restart Home Assistant if prompted.

<!-- ha-marketplace:exclude-end -->

## Configure

Open **Settings → Devices & services → Add integration → Sensirion GATT** and select your gadget. The existing Sensirion BLE integration remains separate, so live sensor records and automations are not replaced.

Use **Refresh gadget settings** after settings change elsewhere. Use **Download logged history** whenever you want to synchronize the device's logger. The **Archived samples** sensor reports the number of unique measurements and the external statistic IDs for graphs.

For detailed setup, data paths, and a statistics graph example, see the [component guide](custom_components/sensirion_gatt/README.md). For the BLE interface, see the [protocol notes](custom_components/sensirion_gatt/docs/protocol.md) and the [MyAmbience write path](custom_components/sensirion_gatt/docs/app-write-path.md).

This community integration is not maintained or endorsed by Sensirion or the Home Assistant project.

## References

- [Sensirion BLE integration](https://www.home-assistant.io/integrations/sensirion_ble/)
- [Sensirion BLE specification](https://sensirion.github.io/ble-services/)
- [MyAmbience manual](https://github.com/Sensirion/myAmbienceManual)
- [Report a problem](https://github.com/chkuendig/hass-sensirion-gadget/issues)

Licensed under [Apache 2.0](LICENSE).
