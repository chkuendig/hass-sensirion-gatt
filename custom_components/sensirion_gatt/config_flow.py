"""Discover Sensirion gadgets without replacing the passive Sensirion BLE integration.

Only MyCO2 is verified and auto-discovered. Other connectable Sensirion gadgets
(SHT4x Smart Gadget, SHT31 Smart Gadget) can be added manually and are untested.
"""

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_ADDRESS

from .const import DOMAIN, SENSIRION_MANUFACTURER_ID


def _is_sensirion(info):
    return SENSIRION_MANUFACTURER_ID in info.manufacturer_data


def _is_myco2(info):
    return _is_sensirion(info) and (info.name or "").casefold().startswith("myco2")


def _title(info):
    suffix = info.address.replace(":", "")[-4:]
    if _is_myco2(info):
        return f"MyCO2 {suffix} controls"
    return f"{info.name or 'Sensirion gadget'} {suffix} controls"


class GadgetConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_bluetooth(self, discovery_info):
        if not _is_myco2(discovery_info):
            return self.async_abort(reason="not_supported")
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._title = _title(discovery_info)
        self.context["title_placeholders"] = {"name": self._title}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=self._title, data={})
        return self.async_show_form(
            step_id="confirm", description_placeholders={"name": self._title}
        )

    def _candidates(self):
        current = self._async_current_ids()
        return {
            info.address: info
            for info in bluetooth.async_discovered_service_info(self.hass, True)
            if _is_sensirion(info) and info.address not in current
        }

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=self._choices[address], data={})
        devices = self._candidates()
        if not devices:
            await bluetooth.async_request_active_scan(self.hass)
            devices = self._candidates()
        if not devices:
            return self.async_abort(reason="no_devices_found")
        self._choices = {address: _title(info) for address, info in devices.items()}
        labels = {
            address: title if _is_myco2(devices[address]) else f"{title} (untested)"
            for address, title in self._choices.items()
        }
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(labels)}),
        )
