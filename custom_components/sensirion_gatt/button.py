"""Explicit history retrieval and settings refresh."""

from homeassistant.components.button import ButtonEntity
from homeassistant.components import persistent_notification
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .entity import GadgetEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities([DownloadButton(coordinator), RefreshButton(coordinator)])


class DownloadButton(GadgetEntity, ButtonEntity):
    _attr_name = "Download logged history"
    _attr_icon = "mdi:download"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator):
        super().__init__(coordinator, "download_history")

    @property
    def available(self):
        return True

    async def async_press(self):
        # Ordinary button users want the measurements that reach HA, even when
        # notifications drop. Strict complete-only export remains an action.
        result = await self.coordinator.async_download(allow_partial=True)
        received = result["samples"]
        expected = result["expected_samples"]
        missing = result["missing_samples"]
        if result["complete"]:
            summary = f"Downloaded all {received:,} samples."
        else:
            summary = (
                f"Partial download: {received:,} of {expected:,} samples "
                f"({missing:,} missing). Missing timestamps remain gaps."
            )
        archive_count = result.get("archive_samples")
        if archive_count is not None:
            summary += (
                f"\n\nArchive: {archive_count:,} distinct readings, "
                f"{result['new_samples']:,} new and {result['duplicate_samples']:,} duplicates "
                "in newly imported files. Hourly statistics were queued for Recorder."
            )
        if result.get("archive_error") or result.get("archive_errors"):
            summary += "\n\nSome readings could not be merged; the CSV is still saved."
        persistent_notification.async_create(
            self.hass,
            f"{summary}\n\nCSV saved on the Home Assistant server: "
            f"`{result['file']}`\n\n"
            "The **Last history download** sensor also shows the file and time range. "
            "Logged history uses separate Recorder statistics, not the live sensor history.",
            title=f"{self.coordinator.name} history download",
            notification_id=f"sensirion_history_{self.coordinator.address.replace(':', '')}",
        )


class RefreshButton(GadgetEntity, ButtonEntity):
    _attr_name = "Refresh gadget settings"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator):
        super().__init__(coordinator, "refresh_settings")

    @property
    def available(self):
        return True

    async def async_press(self):
        await self.coordinator.async_refresh()
        if not self.coordinator.last_update_success:
            raise HomeAssistantError("Could not read gadget settings; see integration logs")
