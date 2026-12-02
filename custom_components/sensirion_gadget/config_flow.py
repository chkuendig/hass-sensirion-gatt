"""Discover MyCO2 without replacing the passive Sensirion BLE integration."""

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_ADDRESS

from .const import DOMAIN


def _supported(info):
    return (
        info.name.casefold().startswith("myco2")
        and 1749 in info.manufacturer_data
    )


def _title(address):
    return f"MyCO2 {address.replace(':', '')[-4:]} controls"


class GadgetConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_bluetooth(self, discovery_info):
        if not _supported(discovery_info):
            return self.async_abort(reason="not_supported")
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._address = discovery_info.address
        self.context["title_placeholders"] = {"name": _title(self._address)}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=_title(self._address), data={})
        return self.async_show_form(
            step_id="confirm", description_placeholders={"name": _title(self._address)}
        )

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=_title(address), data={})
        current = self._async_current_ids()
        devices = {
            info.address: _title(info.address)
            for info in bluetooth.async_discovered_service_info(self.hass, True)
            if _supported(info) and info.address not in current
        }
        if not devices:
            await bluetooth.async_request_active_scan(self.hass)
            devices = {
                info.address: _title(info.address)
                for info in bluetooth.async_discovered_service_info(self.hass, True)
                if _supported(info) and info.address not in current
            }
        if not devices:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(devices)}),
        )
