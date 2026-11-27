"""Decision engine for Smart AC Control."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import *

_LOGGER = logging.getLogger(__name__)


def _in_range(h: float, start: float, end: float) -> bool:
    """True if h in [start, end), supporting ranges that wrap midnight."""
    if start == end:
        return False
    if start < end:
        return start <= h < end
    return h >= start or h < end


def _float(state) -> float | None:
    try:
        return float(state.state)
    except (AttributeError, TypeError, ValueError):
        return None


class SmartACController:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.enabled = True
        self.status: dict = {"state": "starting"}
        self._unsubs: list = []
        self._door_open_since: dict = {}
        self._last_applied: tuple | None = None

    @property
    def cfg(self) -> dict:
        return {**DEFAULTS, **self.entry.data, **self.entry.options}

    # ---- lifecycle -------------------------------------------------------
    async def async_start(self) -> None:
        cfg = self.cfg
        windows = cfg.get(CONF_WINDOWS) or []
        doors = cfg.get(CONF_DOORS) or []
        now = dt_util.utcnow()
        for d in doors:
            if (s := self.hass.states.get(d)) and s.state == "on":
                self._door_open_since[d] = now

        watched = [cfg[CONF_CLIMATE], cfg[CONF_INDOOR], cfg[CONF_OUTDOOR], *windows, *doors]
        self._unsubs.append(async_track_state_change_event(self.hass, watched, self._state_event))
        self._unsubs.append(
            async_track_time_interval(self.hass, self._tick, timedelta(minutes=5))
        )
        await self.async_evaluate()

    @callback
    def async_stop(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()

    async def async_set_enabled(self, value: bool) -> None:
        self.enabled = value
        await self.async_evaluate()

    # ---- events ----------------------------------------------------------
    async def _tick(self, _now) -> None:
        await self.async_evaluate()

    async def _state_event(self, event) -> None:
        cfg = self.cfg
        eid = event.data["entity_id"]
        new = event.data.get("new_state")
        if eid in (cfg.get(CONF_DOORS) or []):
            if new is not None and new.state == "on":
                if eid not in self._door_open_since:
                    self._door_open_since[eid] = dt_util.utcnow()
                    delay = float(cfg[CONF_DOOR_DELAY]) * 60 + 1
                    self._unsubs.append(async_call_later(self.hass, delay, self._tick))
            else:
                self._door_open_since.pop(eid, None)
        await self.async_evaluate()

    # ---- logic -----------------------------------------------------------
    def tariff_period(self) -> str:
        """peak = weekdays 17:00-09:00 (configurable) + all weekend; else off_peak (cheap)."""
        cfg = self.cfg
        now = dt_util.now()
        h = now.hour + now.minute / 60
        if now.weekday() >= 5:
            return "peak" if cfg[CONF_WEEKEND_PEAK] else "off_peak"
        if _in_range(h, cfg[CONF_PEAK_START], cfg[CONF_PEAK_END]):
            return "peak"
        return "off_peak"

    def _blocked(self) -> str | None:
        cfg = self.cfg
        for w in cfg.get(CONF_WINDOWS) or []:
            if (s := self.hass.states.get(w)) and s.state == "on":
                return f"window open: {w}"
        delay = timedelta(minutes=float(cfg[CONF_DOOR_DELAY]))
        now = dt_util.utcnow()
        for d, since in self._door_open_since.items():
            if now - since >= delay:
                return f"door open > {int(cfg[CONF_DOOR_DELAY])} min: {d}"
        return None

    async def async_evaluate(self) -> None:
        cfg = self.cfg
        ac = cfg[CONF_CLIMATE]
        period = self.tariff_period()
        indoor = _float(self.hass.states.get(cfg[CONF_INDOOR]))
        outdoor = _float(self.hass.states.get(cfg[CONF_OUTDOOR]))
        ac_state = self.hass.states.get(ac)

        adj = cfg[CONF_OFFPEAK_OFFSET] if period == "off_peak" else -cfg[CONF_ECO_OFFSET]
        eff_cool = cfg[CONF_COOL_TARGET] - adj
        eff_heat = cfg[CONF_HEAT_TARGET] + adj
        hyst = cfg[CONF_HYSTERESIS]
        current = ac_state.state if ac_state else "unavailable"
        blocked = self._blocked()

        cool_ok = outdoor is None or outdoor >= cfg[CONF_MIN_OUT_COOL]
        heat_ok = outdoor is None or outdoor <= cfg[CONF_MAX_OUT_HEAT]

        if not self.enabled:
            desired, reason = "keep", "control disabled"
        elif indoor is None or current in ("unavailable", "unknown"):
            desired, reason = "keep", "sensor/AC unavailable"
        elif blocked:
            desired, reason = "off", blocked
        elif period == "peak" and cfg[CONF_PEAK_OFF]:
            desired, reason = "off", "peak tariff"
        elif indoor >= eff_cool + hyst and cool_ok:
            desired, reason = "cool", f"{period}: too warm"
        elif indoor <= eff_heat - hyst and heat_ok:
            desired, reason = "heat", f"{period}: too cold"
        elif current == "cool" and indoor > eff_cool and cool_ok:
            desired, reason = "cool", f"{period}: cooling to target"
        elif current == "heat" and indoor < eff_heat and heat_ok:
            desired, reason = "heat", f"{period}: heating to target"
        else:
            desired, reason = "off", "at target / outdoor temp makes it unnecessary"

        group = "cheap" if period == "off_peak" else "eco"
        if desired == "off":
            self._last_applied = None
            if current != "off":
                await self._call("set_hvac_mode", {"hvac_mode": "off"})
        elif desired in ("cool", "heat"):
            setpoint = eff_cool if desired == "cool" else eff_heat
            if current != desired:
                await self._call("set_hvac_mode", {"hvac_mode": desired})
            cur_sp = _float_attr(self.hass.states.get(ac), "temperature")
            if cur_sp != setpoint:
                await self._call("set_temperature", {"temperature": setpoint})
            # Fan / swing / louvres: applied when mode or tariff group changes, so
            # manual tweaks stick until the next change.
            if self._last_applied != (desired, group):
                await self._apply_fan_swing(group)
                self._last_applied = (desired, group)

        self.status = {
            "state": ("disabled" if not self.enabled else desired),
            "reason": reason,
            "tariff_period": period,
            "indoor_temp": indoor,
            "outdoor_temp": outdoor,
            "effective_cool_target": eff_cool,
            "effective_heat_target": eff_heat,
            "blocked_by_opening": blocked,
            "fan_swing_group": group,
        }
        async_dispatcher_send(self.hass, signal(self.entry.entry_id))

    async def _apply_fan_swing(self, group: str) -> None:
        cfg = self.cfg
        ac = cfg[CONF_CLIMATE]
        pairs = (
            (CONF_FAN_CHEAP if group == "cheap" else CONF_FAN_ECO,
             "fan_modes", "fan_mode", "set_fan_mode", "fan_mode"),
            (CONF_SWING_CHEAP if group == "cheap" else CONF_SWING_ECO,
             "swing_modes", "swing_mode", "set_swing_mode", "swing_mode"),
            (CONF_HSWING_CHEAP if group == "cheap" else CONF_HSWING_ECO,
             "swing_horizontal_modes", "swing_horizontal_mode",
             "set_swing_horizontal_mode", "swing_horizontal_mode"),
        )
        for key, list_attr, cur_attr, service, param in pairs:
            want = cfg.get(key)
            if not want:
                continue
            st = self.hass.states.get(ac)
            if st is None:
                return
            supported = st.attributes.get(list_attr) or []
            if want not in supported:
                _LOGGER.debug("%s: '%s' not in %s", ac, want, supported)
                continue
            if st.attributes.get(cur_attr) != want:
                await self._call(service, {param: want})

    async def _call(self, service: str, data: dict) -> None:
        try:
            await self.hass.services.async_call(
                "climate", service,
                {"entity_id": self.cfg[CONF_CLIMATE], **data},
                blocking=True,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("climate.%s failed", service)


def _float_attr(state, attr):
    try:
        return float(state.attributes.get(attr))
    except (AttributeError, TypeError, ValueError):
        return None
