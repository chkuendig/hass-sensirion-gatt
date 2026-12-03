"""Identify the controls device; the passive integration stays independent."""

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class GadgetEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        address = coordinator.address
        data = coordinator.data or {}
        self._attr_unique_id = f"{address}-{key}"
        # GATT-read fields are usually unknown here (the first read runs after
        # platform setup); the coordinator pushes them to the device registry.
        # Omit unknown fields so a restart does not clear registry values.
        info = {
            "connections": {(CONNECTION_BLUETOOTH, address)},
            "identifiers": {(CONNECTION_BLUETOOTH, address)},
            "name": coordinator.config_entry.title,
            "manufacturer": "Sensirion AG",
            "model": data.get("model"),
            "sw_version": data.get("firmware"),
            "hw_version": data.get("hardware"),
            "serial_number": data.get("serial"),
        }
        self._attr_device_info = DeviceInfo(
            **{field: value for field, value in info.items() if value is not None}
        )
