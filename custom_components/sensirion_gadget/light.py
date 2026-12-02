"""The gadget's status LED as a light; HomeKit exports light entities natively."""

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.exceptions import HomeAssistantError

from .entity import GadgetEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([GadgetLight(entry.runtime_data)])


class GadgetLight(GadgetEntity, LightEntity):
    _attr_name = "LED"
    _attr_icon = "mdi:led-on"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator):
        super().__init__(coordinator, "led")

    @property
    def available(self):
        return (self.coordinator.data or {}).get("led_brightness") is not None

    @property
    def is_on(self):
        brightness = (self.coordinator.data or {}).get("led_brightness")
        return brightness is not None and brightness > 0

    @property
    def brightness(self):
        return (self.coordinator.data or {}).get("led_brightness")

    async def async_turn_on(self, **kwargs):
        brightness = kwargs.get("brightness") or 255
        await self._set(brightness)

    async def async_turn_off(self, **kwargs):
        await self._set(0)

    async def _set(self, brightness):
        try:
            await self.coordinator.async_set_led(brightness)
        except HomeAssistantError:
            # The light stays unavailable-to-control but the readback state
            # above remains whatever the gadget really reported.
            raise
