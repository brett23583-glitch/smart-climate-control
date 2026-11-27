"""Config + options flow for Smart AC Control (two steps: devices, then settings)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector as sel

from .const import *


def _num(min_, max_, step, unit=None):
    return sel.NumberSelector(
        sel.NumberSelectorConfig(
            min=min_, max=max_, step=step, unit_of_measurement=unit,
            mode=sel.NumberSelectorMode.BOX,
        )
    )


def _modes(hass, climate, attr):
    """Dropdown filled from the AC's own supported modes (typing a value is also allowed)."""
    st = hass.states.get(climate) if climate else None
    opts = [str(o) for o in (st.attributes.get(attr) or [])] if st else []
    return sel.SelectSelector(
        sel.SelectSelectorConfig(
            options=opts, custom_value=True, mode=sel.SelectSelectorMode.DROPDOWN
        )
    )


def _entity_schema(d: dict) -> vol.Schema:
    def sug(key):
        return {"suggested_value": d.get(key)}

    return vol.Schema(
        {
            vol.Required(CONF_CLIMATE, description=sug(CONF_CLIMATE)):
                sel.EntitySelector(sel.EntitySelectorConfig(domain="climate")),
            vol.Required(CONF_INDOOR, description=sug(CONF_INDOOR)):
                sel.EntitySelector(sel.EntitySelectorConfig(domain="sensor", device_class="temperature")),
            vol.Required(CONF_OUTDOOR, description=sug(CONF_OUTDOOR)):
                sel.EntitySelector(sel.EntitySelectorConfig(domain="sensor", device_class="temperature")),
            vol.Optional(CONF_WINDOWS, description=sug(CONF_WINDOWS)):
                sel.EntitySelector(sel.EntitySelectorConfig(domain="binary_sensor", multiple=True)),
            vol.Optional(CONF_DOORS, description=sug(CONF_DOORS)):
                sel.EntitySelector(sel.EntitySelectorConfig(domain="binary_sensor", multiple=True)),
        }
    )


def _settings_schema(hass, climate, d: dict) -> vol.Schema:
    def dflt(key):
        return d.get(key, DEFAULTS[key])

    def sug(key):
        return {"suggested_value": d.get(key)}

    return vol.Schema(
        {
            vol.Required(CONF_DOOR_DELAY, default=dflt(CONF_DOOR_DELAY)): _num(0, 120, 1, "min"),
            vol.Required(CONF_COOL_TARGET, default=dflt(CONF_COOL_TARGET)): _num(16, 32, 0.5, "°C"),
            vol.Required(CONF_HEAT_TARGET, default=dflt(CONF_HEAT_TARGET)): _num(12, 28, 0.5, "°C"),
            vol.Required(CONF_OFFPEAK_OFFSET, default=dflt(CONF_OFFPEAK_OFFSET)): _num(0, 5, 0.5, "°C"),
            vol.Required(CONF_ECO_OFFSET, default=dflt(CONF_ECO_OFFSET)): _num(0, 6, 0.5, "°C"),
            vol.Required(CONF_HYSTERESIS, default=dflt(CONF_HYSTERESIS)): _num(0.1, 3, 0.1, "°C"),
            vol.Required(CONF_MIN_OUT_COOL, default=dflt(CONF_MIN_OUT_COOL)): _num(5, 35, 0.5, "°C"),
            vol.Required(CONF_MAX_OUT_HEAT, default=dflt(CONF_MAX_OUT_HEAT)): _num(5, 35, 0.5, "°C"),
            vol.Required(CONF_PEAK_OFF, default=dflt(CONF_PEAK_OFF)): sel.BooleanSelector(),
            vol.Required(CONF_PEAK_START, default=dflt(CONF_PEAK_START)): _num(0, 23, 1, "h"),
            vol.Required(CONF_PEAK_END, default=dflt(CONF_PEAK_END)): _num(0, 23, 1, "h"),
            vol.Required(CONF_WEEKEND_PEAK, default=dflt(CONF_WEEKEND_PEAK)): sel.BooleanSelector(),
            vol.Optional(CONF_FAN_CHEAP, description=sug(CONF_FAN_CHEAP)): _modes(hass, climate, "fan_modes"),
            vol.Optional(CONF_FAN_ECO, description=sug(CONF_FAN_ECO)): _modes(hass, climate, "fan_modes"),
            vol.Optional(CONF_SWING_CHEAP, description=sug(CONF_SWING_CHEAP)): _modes(hass, climate, "swing_modes"),
            vol.Optional(CONF_SWING_ECO, description=sug(CONF_SWING_ECO)): _modes(hass, climate, "swing_modes"),
            vol.Optional(CONF_HSWING_CHEAP, description=sug(CONF_HSWING_CHEAP)): _modes(hass, climate, "swing_horizontal_modes"),
            vol.Optional(CONF_HSWING_ECO, description=sug(CONF_HSWING_ECO)): _modes(hass, climate, "swing_horizontal_modes"),
        }
    )


def _finalise(data: dict) -> dict:
    """Make cleared optional fields explicit so they override older saved values."""
    data.setdefault(CONF_WINDOWS, [])
    data.setdefault(CONF_DOORS, [])
    for k in FAN_KEYS:
        data.setdefault(k, "")
    return data


class SmartACConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict = {}

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_CLIMATE])
            self._abort_if_unique_id_configured()
            self._data = dict(user_input)
            return await self.async_step_settings()
        return self.async_show_form(step_id="user", data_schema=_entity_schema({}))

    async def async_step_settings(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="Smart AC Control", data=_finalise({**self._data, **user_input})
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=_settings_schema(self.hass, self._data[CONF_CLIMATE], {}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SmartACOptionsFlow()


class SmartACOptionsFlow(config_entries.OptionsFlow):
    def __init__(self) -> None:
        self._data: dict = {}

    @property
    def _current(self) -> dict:
        return {**self.config_entry.data, **self.config_entry.options}

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            self._data = dict(user_input)
            return await self.async_step_settings()
        return self.async_show_form(step_id="init", data_schema=_entity_schema(self._current))

    async def async_step_settings(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="", data=_finalise({**self._data, **user_input})
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=_settings_schema(self.hass, self._data[CONF_CLIMATE], self._current),
        )
