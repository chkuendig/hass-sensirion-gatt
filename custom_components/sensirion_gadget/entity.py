"""Identify the controls device; the passive integration stays independent."""

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class GadgetEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        address = coordinator.address
        self._attr_unique_id = f"{address}-{key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, address)},
            identifiers={(CONNECTION_BLUETOOTH, address)},
            name=f"MyCO2 {address.replace(':', '')[-4:]} controls",
            manufacturer="Sensirion AG",
            model="Sensirion MyCO2",
            sw_version=(coordinator.data or {}).get("firmware"),
        )
