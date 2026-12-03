"""On-demand GATT operations using Home Assistant's Bluetooth proxy routing."""

import asyncio
from contextlib import asynccontextmanager
import csv
from datetime import datetime, timezone
import logging
from pathlib import Path
import struct
import tempfile

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    AVAILABLE_SAMPLES, DATA_TRANSFER, FIRMWARE_REVISION, FRC, HARDWARE_REVISION,
    LED_BRIGHTNESS, LOGGING_INTERVAL, MODEL_NUMBER,
    REQUESTED_SAMPLES, SERIAL_NUMBER, uuid,
)

# Suffix shared by every Sensirion vendor characteristic (``0000xxxx-…``).
SENSIRION_UUID_SUFFIX = uuid(0)[8:]
from .archive import HistoryArchive
from .history_statistics import publish, statistic_ids
from .protocol import (
    HistoryDecoder, HistoryHeader, ProtocolError,
    decode_brightness, decode_uint, encode_brightness,
)

_LOGGER = logging.getLogger(__name__)


class GadgetCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry):
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=entry.title,
            update_interval=None,  # settings are read at setup and on explicit refresh
        )
        self.address = entry.unique_id
        self.lock = asyncio.Lock()
        self.last_export = None
        self.archive = HistoryArchive(Path(hass.config.path("sensirion_gatt_history")), self.address)
        self.archive_lock = asyncio.Lock()
        self.archive_summary = None
        self.store = Store(hass, 1, f"sensirion_gatt.{entry.entry_id}.export")
        self.characteristics = {}

    @asynccontextmanager
    async def _connection(self):
        async with self.lock:
            client = None
            try:
                device = bluetooth.async_ble_device_from_address(
                    self.hass, self.address, connectable=True
                )
                if device is None:
                    raise HomeAssistantError("No connectable Bluetooth scanner sees the gadget")
                async with asyncio.timeout(45):
                    client = await establish_connection(
                        BleakClientWithServiceCache, device, self.name, max_attempts=2,
                    )
                self.characteristics = {
                    ch.uuid: list(ch.properties)
                    for svc in client.services for ch in svc.characteristics
                }
                _LOGGER.debug("Gadget GATT characteristics: %s", self.characteristics)
                # Only MyCO2 is verified. Other Sensirion gadgets are accepted
                # (untested) as long as they expose the Sensirion vendor GATT
                # base; each feature below checks for its own characteristic.
                if not any(u.endswith(SENSIRION_UUID_SUFFIX) for u in self.characteristics):
                    raise ProtocolError("No Sensirion gadget characteristics found")
                yield client
            except (BleakError, TimeoutError, ProtocolError) as err:
                raise HomeAssistantError(f"Gadget GATT operation failed: {err}") from err
            finally:
                if client is not None:
                    try:
                        async with asyncio.timeout(10):
                            await client.disconnect()
                    except (BleakError, TimeoutError) as err:
                        _LOGGER.debug("Gadget disconnect failed: %s", err)

    @staticmethod
    def _require(client, char_uuid, feature):
        if not client.services.get_characteristic(char_uuid):
            raise HomeAssistantError(f"This gadget does not support {feature}")

    async def _read_settings(self, client):
        def present(char_uuid):
            return bool(client.services.get_characteristic(char_uuid))

        async def read_text(char_uuid):
            if not present(char_uuid):
                return None
            return bytes(await client.read_gatt_char(char_uuid)).decode("utf-8", "replace").rstrip("\0")

        async def read_uint(char_uuid, size):
            if not present(char_uuid):
                return None
            return decode_uint(await client.read_gatt_char(char_uuid), size)

        brightness = None
        if present(LED_BRIGHTNESS):
            try:
                brightness = decode_brightness(bytes(await client.read_gatt_char(LED_BRIGHTNESS)))
            except ProtocolError as err:
                _LOGGER.warning("Cannot decode this firmware's LED setting: %s", err)

        return {
            "led_brightness": brightness,
            "logging_interval_ms": await read_uint(LOGGING_INTERVAL, 4),
            "available_samples": await read_uint(AVAILABLE_SAMPLES, 2),
            "firmware": await read_text(FIRMWARE_REVISION),
            "hardware": await read_text(HARDWARE_REVISION),
            "model": await read_text(MODEL_NUMBER),
            "serial": await read_text(SERIAL_NUMBER),
            "frc_present": present(FRC),
        }

    def _update_device_registry(self, data):
        """Entities capture DeviceInfo before the first GATT read; push it now."""
        fields = {
            "sw_version": data.get("firmware"),
            "hw_version": data.get("hardware"),
            "serial_number": data.get("serial"),
            "model": data.get("model"),
        }
        fields = {key: value for key, value in fields.items() if value}
        if not fields:
            return
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(registry, self.config_entry.entry_id):
            registry.async_update_device(device.id, **fields)

    async def _async_update_data(self):
        try:
            async with self._connection() as client, asyncio.timeout(30):
                data = await self._read_settings(client)
        except (HomeAssistantError, TimeoutError) as err:
            raise UpdateFailed(str(err)) from err
        self._update_device_registry(data)
        return data

    async def async_set_led(self, brightness: int):
        """Write the secured LED brightness and verify actual readback.

        The production MyCO2 requires the 4-byte ``B5 4C 00 VV`` format
        (19637 verification prefix); any other size/layout is ACKed over
        BLE but silently ignored, so the readback is the only proof of
        success. Never assume success from the write ACK alone.
        """
        if not 0 <= brightness <= 255:
            raise HomeAssistantError("LED brightness must be between 0 and 255")
        async with self._connection() as client, asyncio.timeout(20):
            self._require(client, LED_BRIGHTNESS, "LED brightness")
            old = decode_brightness(bytes(await client.read_gatt_char(LED_BRIGHTNESS)))
            if old != brightness:
                await client.write_gatt_char(
                    LED_BRIGHTNESS, encode_brightness(brightness), response=True
                )
                await asyncio.sleep(0.5)
            readback = decode_brightness(bytes(await client.read_gatt_char(LED_BRIGHTNESS)))
            if self.data is not None:
                self.async_set_updated_data({**self.data, "led_brightness": readback})
            if readback != brightness:
                raise HomeAssistantError("The gadget did not accept the LED write")

    async def async_set_logging_interval(self, seconds: int):
        """Change logger interval only after the service requires confirmation."""
        if not 5 <= seconds <= 86400:
            raise HomeAssistantError("Logging interval is outside the supported input range")
        async with self._connection() as client, asyncio.timeout(30):
            self._require(client, LOGGING_INTERVAL, "a logging interval")
            old = decode_uint(await client.read_gatt_char(LOGGING_INTERVAL), 4)
            if old != seconds * 1000:
                await client.write_gatt_char(
                    LOGGING_INTERVAL, struct.pack("<I", seconds * 1000), response=True
                )
                await asyncio.sleep(0.5)
            interval = decode_uint(await client.read_gatt_char(LOGGING_INTERVAL), 4)
            if interval != seconds * 1000:
                raise HomeAssistantError("Gadget did not accept the requested logging interval")
            samples = decode_uint(await client.read_gatt_char(AVAILABLE_SAMPLES), 2)
            self.async_set_updated_data({
                **(self.data or {}), "logging_interval_ms": interval,
                "available_samples": samples,
            })

    async def async_recalibrate(self, reference_ppm: int, verification: bytes):
        """Submit one authorized FRC request using the vendor-supplied value.

        The production BLE protocol requires explicit manufacturer
        authorization. No verification value is embedded or inferred.
        A GATT acknowledgment does not establish calibration success.
        """
        if len(verification) != 2 or not 400 <= reference_ppm <= 2000:
            raise HomeAssistantError("Invalid authorized recalibration parameters")
        async with self._connection() as client, asyncio.timeout(20):
            self._require(client, FRC, "forced recalibration")
            await client.write_gatt_char(
                FRC, verification + struct.pack("<H", reference_ppm), response=True
            )

    async def async_sync_archive(self, current_file=None, interval_ms=None):
        """Merge CSV downloads and publish independent Recorder statistics."""
        async with self.archive_lock:
            summary, hourly = await self.hass.async_add_executor_job(
                self.archive.sync, Path(current_file) if current_file else None, interval_ms,
            )
            summary["statistic_ids"] = statistic_ids(self.address)
            self.archive_summary = summary
            for err in summary["archive_errors"]:
                _LOGGER.warning("History import skipped: %s", err)
            publish(self.hass, self.address, hourly)
            self.async_update_listeners()
            return summary

    async def async_download(self, max_samples: int = 65535, allow_partial: bool = False):
        """Export a full snapshot, or an explicitly requested, gap-aware partial one."""
        if not 1 <= max_samples <= 65535:
            raise HomeAssistantError("Sample limit must be between 1 and 65535")
        async with self._connection() as client, asyncio.timeout(900):
            for char_uuid in (AVAILABLE_SAMPLES, REQUESTED_SAMPLES, DATA_TRANSFER):
                self._require(client, char_uuid, "logger history download")
            available = decode_uint(await client.read_gatt_char(AVAILABLE_SAMPLES), 2)
            if not available:
                raise HomeAssistantError("The gadget has no logged samples")
            previous = bytes(await client.read_gatt_char(REQUESTED_SAMPLES))
            decode_uint(previous, 2)
            requested = struct.pack("<H", max_samples)
            queue = asyncio.Queue()

            def notify(_characteristic, data):
                queue.put_nowait((bytes(data), datetime.now(timezone.utc)))

            started = False
            changed = previous != requested
            try:
                if changed:
                    await client.write_gatt_char(REQUESTED_SAMPLES, requested, response=True)
                await client.start_notify(DATA_TRANSFER, notify)
                started = True
                packet, received = await asyncio.wait_for(queue.get(), 20)
                header = HistoryHeader.parse(packet, received)
                if header.count > max_samples:
                    raise ProtocolError("Gadget returned more samples than requested")
                decoder = HistoryDecoder(header, allow_partial=allow_partial)
                while not decoder.finished:
                    try:
                        packet, _ = await asyncio.wait_for(queue.get(), 20)
                    except TimeoutError:
                        if allow_partial and decoder.samples:
                            break
                        raise
                    decoder.add(packet)
            finally:
                if client.is_connected:
                    try:
                        if started:
                            async with asyncio.timeout(10):
                                await client.stop_notify(DATA_TRANSFER)
                    finally:
                        if changed and client.is_connected:
                            async with asyncio.timeout(10):
                                await client.write_gatt_char(REQUESTED_SAMPLES, previous, response=True)
            result = await self.hass.async_add_executor_job(
                self._save_csv, decoder.samples, header.interval_ms, header.count,
            )
            try:
                result.update(await self.async_sync_archive(result["file"], header.interval_ms))
            except Exception as err:
                # A Recorder/archive failure must never destroy the raw export.
                _LOGGER.exception("History CSV saved, but Recorder import failed")
                result["archive_error"] = str(err)
            self.last_export = result
            await self.store.async_save(result)
            self.async_update_listeners()
            return result

    def _save_csv(self, samples, interval_ms, expected_samples):
        folder = Path(self.hass.config.path("sensirion_gatt_history"))
        folder.mkdir(mode=0o700, exist_ok=True)
        complete = len(samples) == expected_samples
        suffix = "" if complete else "_partial"
        name = f"{self.address.replace(':', '')}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}{suffix}.csv"
        dest = folder / name
        temp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", newline="", encoding="utf-8", dir=folder, delete=False
            ) as stream:
                temp = Path(stream.name)
                writer = csv.writer(stream)
                writer.writerow(("timestamp_utc", "temperature_c", "humidity_pct", "co2_ppm"))
                for sample in samples:
                    writer.writerow((sample.timestamp.isoformat(), round(sample.temperature, 3),
                                     round(sample.humidity, 3), sample.co2))
            temp.replace(dest)
        except Exception:
            if temp is not None:
                temp.unlink(missing_ok=True)
            raise
        return {
            "file": str(dest), "samples": len(samples), "interval_ms": interval_ms,
            "complete": complete, "expected_samples": expected_samples,
            "missing_samples": expected_samples - len(samples),
            "oldest": samples[0].timestamp.isoformat() if samples else None,
            "newest": samples[-1].timestamp.isoformat() if samples else None,
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
