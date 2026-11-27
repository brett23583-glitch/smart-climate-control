"""Smart AC Control integration."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS
from .controller import SmartACController


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    controller = SmartACController(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await controller.async_start()
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    controller: SmartACController = hass.data[DOMAIN].pop(entry.entry_id)
    controller.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
