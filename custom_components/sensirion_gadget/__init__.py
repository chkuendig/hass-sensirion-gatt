"""Additional GATT controls for Sensirion's production SCD4x gadget."""

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.service import async_register_admin_service

from .const import DOMAIN, FRC_VERIFICATION_PREFIX
from .coordinator import GadgetCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BUTTON, Platform.LIGHT]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass, config):
    def coordinator_for(device_id):
        device = dr.async_get(hass).async_get(device_id)
        if device is None:
            raise HomeAssistantError("Unknown device")
        for entry in hass.config_entries.async_entries(DOMAIN):
            if (
                entry.entry_id == device.config_entry_id
                and entry.state is ConfigEntryState.LOADED
                and isinstance(getattr(entry, "runtime_data", None), GadgetCoordinator)
            ):
                return entry.runtime_data
        raise HomeAssistantError("This device has no loaded Sensirion CO₂ Gadget Controls entry")

    async def download(call):
        coordinator = coordinator_for(call.data["device_id"])
        return await coordinator.async_download(call.data["max_samples"], call.data["allow_partial"])

    async def set_logging_interval(call):
        if call.data["confirm_erase_history"] is not True:
            raise HomeAssistantError("Changing the interval erases the onboard history; download it first")
        coordinator = coordinator_for(call.data["device_id"])
        await coordinator.async_set_logging_interval(call.data["seconds"])

    async_register_admin_service(
        hass, DOMAIN, "set_logging_interval", set_logging_interval,
        schema=vol.Schema({
            vol.Required("device_id"): cv.string,
            vol.Required("seconds"): vol.All(vol.Coerce(int), vol.Range(min=5, max=86400)),
            vol.Required("confirm_erase_history"): cv.boolean,
        }),
    )

    async def recalibrate(call):
        if call.data["confirm"] is not True:
            raise HomeAssistantError("Confirm that the gadget is stabilized next to a calibrated reference")
        coordinator = coordinator_for(call.data["device_id"])
        code = call.data["verification_code"]
        await coordinator.async_recalibrate(
            call.data["reference_ppm"], bytes.fromhex(code) if code else None
        )

    async_register_admin_service(
        hass, DOMAIN, "recalibrate", recalibrate,
        schema=vol.Schema({
            vol.Required("device_id"): cv.string,
            vol.Required("reference_ppm"): vol.All(vol.Coerce(int), vol.Range(min=400, max=2000)),
            vol.Optional("verification_code", default=FRC_VERIFICATION_PREFIX.hex()): vol.All(
                cv.string, vol.Match(r"^[0-9a-fA-F]{4}$")
            ),
            vol.Required("confirm"): cv.boolean,
        }),
    )
    async_register_admin_service(
        hass, DOMAIN, "download_history", download,
        schema=vol.Schema({
            vol.Required("device_id"): cv.string,
            vol.Optional("allow_partial", default=False): cv.boolean,
            vol.Optional("max_samples", default=65535): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=65535)
            ),
        }),
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass, entry):
    coordinator = entry.runtime_data = GadgetCoordinator(hass, entry)
    coordinator.last_export = await coordinator.store.async_load()
    # Expose the manual refresh/download buttons even when only advertisements
    # can currently be received; a weak GATT link must not block setup forever.
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, coordinator.async_refresh(), "read MyCO2 settings")
    entry.async_create_background_task(hass, coordinator.async_sync_archive(), "merge MyCO2 history")
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
