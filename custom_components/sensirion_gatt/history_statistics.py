"""Publish hourly sensor aggregates via Home Assistant's supported Recorder API."""

from datetime import datetime, timezone

from homeassistant.components.recorder.models.statistics import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics

from .const import DOMAIN

SIGNALS = (
    ("temperature", "Temperature", "°C", "temperature"),
    ("humidity", "Humidity", "%", "unitless"),
    ("carbon_dioxide", "Carbon dioxide", "ppm", "unitless"),
)


def statistic_ids(address):
    base = address.replace(":", "").lower()
    return {
        key: f"{DOMAIN}:{base}_{key}" for key, _, _, _ in SIGNALS
    }


def publish(hass, address, hourly):
    """Upsert only our own external statistic IDs (never live entity stats)."""
    if not hourly:
        return
    ids = statistic_ids(address)
    for index, (key, name, unit, unit_class) in enumerate(SIGNALS):
        offset = 1 + index * 3
        metadata = {
            "statistic_id": ids[key],
            "source": DOMAIN,
            "name": f"MyCO2 {address[-5:].replace(':', '')} logged {name}",
            "unit_of_measurement": unit,
            "unit_class": unit_class,
            "mean_type": StatisticMeanType.ARITHMETIC,
            "has_sum": False,
        }
        rows = [{
            "start": datetime.fromtimestamp(row[0] / 1000, timezone.utc),
            "min": row[offset], "max": row[offset + 1], "mean": row[offset + 2],
        } for row in hourly]
        async_add_external_statistics(hass, metadata, rows)
