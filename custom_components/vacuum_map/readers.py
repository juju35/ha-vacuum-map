"""The integrations whose robots have one map, each read by its own module (see pixel_map.MapReader)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from .ecovacs import EcovacsReader
from .eufy import EufyReader
from .narwal import NarwalReader
from .pixel_map import MapReader
from .valetudo import ValetudoReader

READERS = (EufyReader, NarwalReader, ValetudoReader, EcovacsReader)


def find_reader(hass: HomeAssistant, entity_id: str) -> MapReader | None:
    """What reads the map of a vacuum, if one of them does."""
    return next((reader for kind in READERS if (reader := kind.find(hass, entity_id)) is not None), None)
