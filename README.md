# Sensirion MyCO2 Gadget (SCD4x) Controls

![Sensirion CO₂ gadget controls](logo.png)

A companion integration for the [production Sensirion MyCO2 gadget](https://sensirion.com/products/catalog/SCD4x-CO2-Gadget). It adds connected settings and logger history alongside the built-in **Sensirion BLE** integration. Keep Sensirion BLE installed to receive live CO₂, temperature, and humidity readings.

## Features

- A brightness-capable status LED light entity, suitable for HomeKit Bridge.
- Read firmware version, logging interval, and stored sample count.
- Download recorded measurements into private CSV files.
- Merge repeated and partial downloads into a durable, deduplicated archive.
- Publish separate hourly minimum, mean, and maximum measurements to Home Assistant Recorder's long-term statistics.
- Change the onboard logging interval with explicit confirmation of history deletion.
- Forced recalibration through a separately supplied manufacturer authorization value and a stable, independently measured CO₂ reference. Use MyAmbience unless Sensirion has provided a supported authorization value.

The integration makes short-lived BLE connections through a local Bluetooth adapter or connectable ESPHome proxy. A strong signal is important for history transfers. Incomplete transfers are labelled, with sample gaps retained rather than fabricated.

<!-- ha-marketplace:exclude-start -->
## Installation via Home Assistant Marketplace

[![Open the repository in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=chkuendig&repository=hass-sensirion-gadget&category=integration)

Requires Home Assistant 2026.11.3 or later. Open the link above or **Settings → Marketplace → Add from link**, select the repository, then install the integration. Restart Home Assistant if prompted.

<!-- ha-marketplace:exclude-end -->

## Configure

Open **Settings → Devices & services → Add integration → Sensirion CO₂ Gadget Controls** and select your gadget. The existing Sensirion BLE integration remains separate, so live sensor records and automations are not replaced.

Use **Refresh gadget settings** after settings change elsewhere. Use **Download logged history** whenever you want to synchronize the device's logger. The **Archived samples** sensor reports the number of unique measurements and the external statistic IDs for graphs.

For detailed setup, data paths, and a statistics graph example, see the [component guide](custom_components/sensirion_gadget/README.md). For the BLE interface and authorization limitations, see [protocol notes](custom_components/sensirion_gadget/docs/protocol.md).

This community integration is not maintained or endorsed by Sensirion or the Home Assistant project.

## References

- [Sensirion BLE specification](https://sensirion.github.io/ble-services/)
- [MyAmbience manual](https://github.com/Sensirion/myAmbienceManual)
- [Report a problem](https://github.com/chkuendig/hass-sensirion-gadget/issues)

Licensed under [Apache 2.0](LICENSE).
