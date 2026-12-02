# Supported BLE interfaces

The integration uses the production MyCO2 gadget's normal GATT services.
See the [Sensirion BLE services specification](https://sensirion.github.io/ble-services/)
and the [official reference DIY firmware](https://github.com/Sensirion/arduino-ble-gadget).

- Live temperature, RH and CO₂ stay with Home Assistant's built-in Sensirion BLE
  integration.
- Status LED brightness works through a normal unsigned brightness write,
  checked against the device's readback. No private verification mechanism is
  used for LED operations.
- The data logger provides interval, available count and notification packets.
  We support published MyCO2 history sample types 7 and 9. A download retains
  the raw timestamped measurements and optionally records gaps, then merges
  valid samples and publishes hourly external statistics.
- Changing the logging interval can discard logged data and requires explicit
  confirmation.
- Forced recalibration is only available when Sensirion supplies the required
  manufacturer verification value. No private value is distributed. The
  service requires a stable, independently measured reference and explicit
  confirmation. A GATT acknowledgment is not calibration verification.

No production firmware export, update, debug access or undocumented
verification mechanism is implemented here.
