"""Vacuum Map: a clean, live map of robot vacuums, drawn by its own Lovelace card."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType

from .const import (
    CARD_URL,
    DATA_CACHE,
    DATA_DREAME,
    DATA_EUFY,
    DATA_LIVE,
    DATA_MAPS,
    DATA_ROOMBA,
    DATA_SUBSCRIPTIONS,
    DOMAIN,
    THREE_URL,
    VERSION,
)
from .dreame import DREAME, DreameCache
from .ecovacs import ECOVACS
from .eufy import EUFY, EufyCache
from .live import LivePoller
from .narwal import NARWAL
from .pixel_map import MapStore
from .roomba_plus import ROOMBA_PLUS, RoombaFollower
from .source import ROBOROCK, GeometryCache
from .websocket import async_register

_LOGGER = logging.getLogger(__name__)

# The integrations whose cards subscribe again when one of their entries unloads
PLATFORMS = (ROBOROCK, ROOMBA_PLUS, DREAME, EUFY, NARWAL, ECOVACS)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
# Set once the card is loaded, cleared when the entry is removed
CARD_LOADED = f"{DOMAIN}_card_loaded"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the card and load it on every dashboard."""
    base = Path(__file__).parent
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(CARD_URL, str(base / "frontend" / "vacuum-map-card.js"), True),
            StaticPathConfig(THREE_URL, str(base / "frontend" / "vendor" / "three.min.js"), True),
        ]
    )
    async_register(hass)

    async def _register(_: Event | None = None) -> None:
        if not hass.data.get(CARD_LOADED) and hass.config_entries.async_entries(DOMAIN):
            await _async_load_card(hass)

    if hass.state is CoreState.running:
        await _register()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _register)
    return True


async def _async_load_card(hass: HomeAssistant) -> None:
    """Add the card to the dashboard resources, or load it on every page in YAML mode."""
    hass.data[CARD_LOADED] = True
    if not await _async_register_resource(hass):
        add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")


def _storage_resources(hass: HomeAssistant) -> Any | None:
    """The dashboard resources collection when it is editable from the UI.

    hass.data["lovelace"] is a dataclass whose `mode` field became `resource_mode` in Home Assistant 2026.2.
    """
    lovelace = hass.data.get("lovelace")
    if getattr(lovelace, "resource_mode", getattr(lovelace, "mode", None)) != "storage":
        return None
    return getattr(lovelace, "resources", None)


async def _async_register_resource(hass: HomeAssistant) -> bool:
    """Add or update the card in Settings → Dashboards → Resources."""
    if (resources := _storage_resources(hass)) is None:
        return False
    url = f"{CARD_URL}?v={VERSION}"
    try:
        await resources.async_get_info()  # loads the collection from storage
        existing = [item for item in resources.async_items() if item.get("url", "").split("?")[0] == CARD_URL]
        if not existing:
            await resources.async_create_item({"res_type": "module", "url": url})
            return True
        if existing[0]["url"] != url:
            await resources.async_update_item(existing[0]["id"], {"res_type": "module", "url": url})
        for duplicate in existing[1:]:
            await resources.async_delete_item(duplicate["id"])
    except Exception:  # noqa: BLE001 - never block the integration on the card
        _LOGGER.exception("Could not register the Vacuum Map card as a dashboard resource")
        return False
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Follow the maps of the robots."""
    hass.data[DOMAIN] = {
        DATA_CACHE: GeometryCache(),
        DATA_SUBSCRIPTIONS: set(),
        DATA_LIVE: LivePoller(hass, entry),
        DATA_DREAME: DreameCache(),
        DATA_EUFY: EufyCache(),
        DATA_MAPS: MapStore(),
        # A robot followed by other entities: its cards subscribe again, to follow them too
        DATA_ROOMBA: RoombaFollower(hass, lambda vacuum: _end_subscriptions(hass, entity_id=vacuum)),
    }
    if hass.state is CoreState.running and not hass.data.get(CARD_LOADED):
        await _async_load_card(hass)
    # Roomba+ robots are followed from now on, whether a card is open or not: their path is complete when one opens
    await hass.data[DOMAIN][DATA_ROOMBA].async_load()
    hass.data[DOMAIN][DATA_ROOMBA].start()
    # So are the Eufy robots: Eufy Clean keeps their path in pixels of a map that changes
    for loaded in hass.config_entries.async_entries(EUFY):
        if loaded.state is ConfigEntryState.LOADED:
            hass.data[DOMAIN][DATA_EUFY].follow(hass, loaded.entry_id)

    @callback
    def _entry_changed(change: ConfigEntryChange, changed: ConfigEntry) -> None:
        """An entry of an integration followed here unloads: its coordinators or entities are gone, the cards
        subscribe again. (Not MQTT: the camera of a Valetudo robot is looked up at each reading.)"""
        if changed.domain == EUFY:
            if changed.state is ConfigEntryState.LOADED:
                hass.data[DOMAIN][DATA_EUFY].follow(hass, changed.entry_id)
            else:
                hass.data[DOMAIN][DATA_EUFY].unfollow(changed.entry_id)
        if changed.domain in PLATFORMS and changed.state is not ConfigEntryState.LOADED:
            # Its maps go with it: none is kept from one load to the next
            if cache := hass.data[DOMAIN].get({DREAME: DATA_DREAME, EUFY: DATA_EUFY}.get(changed.domain)):
                cache.clear()
            hass.data[DOMAIN][DATA_MAPS].forget(changed.domain)
            _end_subscriptions(hass, platform=changed.domain)

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _entry_changed))
    return True


@callback
def _end_subscriptions(hass: HomeAssistant, platform: str | None = None, entity_id: str | None = None) -> None:
    """End the card subscriptions (those of one integration or one vacuum when given): the cards subscribe again."""
    for end in list(hass.data.get(DOMAIN, {}).get(DATA_SUBSCRIPTIONS, ())):
        if platform is not None and getattr(end, "platform", None) != platform:
            continue
        if entity_id is not None and getattr(end, "entity_id", None) != entity_id:
            continue
        end()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    _end_subscriptions(hass)
    if live := hass.data.get(DOMAIN, {}).get(DATA_LIVE):
        live.stop()
    if follower := hass.data.get(DOMAIN, {}).get(DATA_ROOMBA):
        follower.stop()
    if eufy := hass.data.get(DOMAIN, {}).get(DATA_EUFY):
        eufy.unfollow()
    hass.data.pop(DOMAIN, None)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the card resource with the entry."""
    if (resources := _storage_resources(hass)) is None:
        return
    hass.data[CARD_LOADED] = False
    for item in list(resources.async_items()):
        if item.get("url", "").split("?")[0] == CARD_URL:
            await resources.async_delete_item(item["id"])
