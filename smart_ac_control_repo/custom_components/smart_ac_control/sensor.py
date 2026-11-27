"""Status sensor."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, signal


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SmartACStatus(hass.data[DOMAIN][entry.entry_id], entry)])


class SmartACStatus(SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Status"
    _attr_icon = "mdi:air-conditioner"
    _attr_should_poll = False

    def __init__(self, controller, entry):
        self._c = controller
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_status"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name="Smart AC Control"
        )

    async def async_added_to_hass(self):
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, signal(self._entry.entry_id), self.async_write_ha_state
            )
        )

    @property
    def native_value(self):
        return self._c.status.get("state")

    @property
    def extra_state_attributes(self):
        return {k: v for k, v in self._c.status.items() if k != "state"}
