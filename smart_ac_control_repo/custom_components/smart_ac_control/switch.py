"""Master enable switch."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, signal


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SmartACSwitch(hass.data[DOMAIN][entry.entry_id], entry)])


class SmartACSwitch(SwitchEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_name = "Enabled"
    _attr_icon = "mdi:power"
    _attr_should_poll = False

    def __init__(self, controller, entry):
        self._c = controller
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_enabled"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name="Smart AC Control"
        )

    async def async_added_to_hass(self):
        if (last := await self.async_get_last_state()) is not None:
            self._c.enabled = last.state != "off"
            await self._c.async_evaluate()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, signal(self._entry.entry_id), self.async_write_ha_state
            )
        )

    @property
    def is_on(self):
        return self._c.enabled

    async def async_turn_on(self, **kwargs):
        await self._c.async_set_enabled(True)

    async def async_turn_off(self, **kwargs):
        await self._c.async_set_enabled(False)
