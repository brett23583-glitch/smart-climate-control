"""Constants for Smart AC Control."""
DOMAIN = "smart_ac_control"
PLATFORMS = ["sensor", "switch"]

CONF_CLIMATE = "climate_entity"
CONF_INDOOR = "indoor_sensor"
CONF_OUTDOOR = "outdoor_sensor"
CONF_WINDOWS = "window_sensors"
CONF_DOORS = "door_sensors"
CONF_DOOR_DELAY = "door_delay_minutes"
CONF_COOL_TARGET = "cool_target"
CONF_HEAT_TARGET = "heat_target"
CONF_OFFPEAK_OFFSET = "offpeak_offset"
CONF_ECO_OFFSET = "eco_offset"
CONF_HYSTERESIS = "hysteresis"
CONF_MIN_OUT_COOL = "min_outdoor_for_cooling"
CONF_MAX_OUT_HEAT = "max_outdoor_for_heating"
CONF_PEAK_OFF = "peak_off"
CONF_PEAK_START = "peak_start_hour"
CONF_PEAK_END = "peak_end_hour"
CONF_WEEKEND_PEAK = "weekend_all_peak"
CONF_FAN_CHEAP = "fan_mode_cheap"
CONF_FAN_ECO = "fan_mode_peak_eco"
CONF_SWING_CHEAP = "swing_mode_cheap"
CONF_SWING_ECO = "swing_mode_peak_eco"
CONF_HSWING_CHEAP = "swing_horizontal_cheap"
CONF_HSWING_ECO = "swing_horizontal_peak_eco"
FAN_KEYS = (CONF_FAN_CHEAP, CONF_FAN_ECO, CONF_SWING_CHEAP, CONF_SWING_ECO,
            CONF_HSWING_CHEAP, CONF_HSWING_ECO)

DEFAULTS = {
    CONF_DOOR_DELAY: 10,
    CONF_COOL_TARGET: 24.0,
    CONF_HEAT_TARGET: 21.0,
    CONF_OFFPEAK_OFFSET: 1.5,
    CONF_ECO_OFFSET: 2.0,
    CONF_HYSTERESIS: 0.5,
    CONF_MIN_OUT_COOL: 18.0,
    CONF_MAX_OUT_HEAT: 20.0,
    CONF_PEAK_OFF: True,
    CONF_PEAK_START: 17,
    CONF_PEAK_END: 9,
    CONF_WEEKEND_PEAK: True,
}

def signal(entry_id: str) -> str:
    return f"{DOMAIN}_update_{entry_id}"
