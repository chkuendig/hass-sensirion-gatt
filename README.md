[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
#  Sensirion MyCO2 Gadget (SCD4x) Controls
This component adds connected controls and history download for the [Sensirion MyCO2 gadget](https://sensirion.com/products/catalog/SCD4x-CO2-Gadget) — Sensirion's production CO₂ traffic-light demonstrator — to Home Assistant.

![Sensirion MyCO2 gadget](myco2_gadget.png)
*(image: [Sensirion myAmbienceManual](https://github.com/Sensirion/myAmbienceManual))*

The MyCO2 is a USB-powered SCD4x sensor with an RGB LED showing indoor air quality (green ≤ 1000 ppm, yellow ≤ 1600 ppm, red above) and a BLE module for the free MyAmbience app. This component complements the built-in `sensirion_ble` integration, which keeps providing the live temperature, humidity and CO₂ sensors from connectionless advertisements. Each component gets its own device, so the controls appear as **MyCO2 XXXX controls**.

## What it adds

| Feature | How |
|---|---|
| LED status and control as a light | **LED** light entity — exportable to Apple Home through the [HomeKit integration](https://www.home-assistant.io/integrations/homekit/), like any other light |
| Download the logged history | **Download logged history** button or `sensirion_gadget.download_history` action; private CSV, gap-aware partial exports supported |
| Durable history in HA | Deduplicated SQLite archive plus hourly min/mean/max as external Recorder statistics |
| Change the logging interval | `sensirion_gadget.set_logging_interval` action (erases onboard history — confirmed first) |
| Forced recalibration | `sensirion_gadget.recalibrate` action, deliberately a service and not a UI field; needs an explicit confirmation |
| Diagnostics | firmware version, logging interval, stored samples, last download, archive status |

## Setup

Add **Sensirion CO₂ Gadget Controls** from Bluetooth discovery or from Add integration. Requires a connectable Bluetooth adapter or an ESPHome Bluetooth proxy. There is no persistent BLE connection and no automatic polling — use **Refresh gadget settings** after changing anything in MyAmbience.

Install as `custom_components/sensirion_gadget`, or via HACS (custom repositories).

## Protocol

The GATT layout follows the [Sensirion BLE services specification](https://sensirion.github.io/ble-services/), but two production details are not in it: the LED write format (a single byte on characteristic 8101 — the four-byte write the DIY firmware uses is acknowledged but ignored by production firmware 1.5) and the forced-recalibration prefix. Both were recovered from the official MyAmbience app and are documented with provenance in [docs/protocol.md](docs/protocol.md) and [docs/myambience-analysis.md](docs/myambience-analysis.md).

## More details

See the component [README](custom_components/sensirion_gadget/README.md) for usage details, the [SCD4x CO₂ Gadget user guide](https://sensirion.com/media/documents/033FD1CE/617BD95D/Sensirion_CO2_Sensors_SCD4x_CO2_Gadget_User_Guide_1.pdf) and the [MyAmbience manual](https://github.com/Sensirion/myAmbienceManual).
