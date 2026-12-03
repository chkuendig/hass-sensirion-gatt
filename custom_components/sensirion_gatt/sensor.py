"""GATT diagnostic entities."""

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.util import dt as dt_util

from .entity import GadgetEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities([
        GadgetSensor(coordinator, "logging_interval_ms", "Logging interval", UnitOfTime.SECONDS),
        GadgetSensor(coordinator, "available_samples", "Stored samples", "samples"),
        GadgetSensor(coordinator, "firmware", "Firmware version", None),
        HistoryExportSensor(coordinator),
        ArchiveSensor(coordinator),
    ])


class GadgetSensor(GadgetEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key, name, unit):
        super().__init__(coordinator, key)
        self.key = key
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        if key == "logging_interval_ms":
            self._attr_device_class = SensorDeviceClass.DURATION

    @property
    def native_value(self):
        value = (self.coordinator.data or {}).get(self.key)
        if value is None:
            return None
        if self.key == "logging_interval_ms":
            return value / 1000
        return value


class HistoryExportSensor(GadgetEntity, SensorEntity):
    _attr_name = "Last history download"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator):
        super().__init__(coordinator, "last_export")

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        result = self.coordinator.last_export
        return dt_util.parse_datetime(result["downloaded_at"]) if result else None

    @property
    def extra_state_attributes(self):
        return self.coordinator.last_export or {}


class ArchiveSensor(GadgetEntity, SensorEntity):
    """Count of distinct archived logger samples, independent of the BLE link."""

    _attr_name = "Archived samples"
    _attr_native_unit_of_measurement = "samples"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:database"

    def __init__(self, coordinator):
        super().__init__(coordinator, "archived_samples")

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return (self.coordinator.archive_summary or {}).get("archive_samples")

    @property
    def extra_state_attributes(self):
        return self.coordinator.archive_summary or {}
