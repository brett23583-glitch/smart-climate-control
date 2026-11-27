# Smart AC Control

Tariff-aware climate control for Home Assistant, configured entirely from the UI.

- **Peak (default):** weekdays 5pm-9am plus all weekend -> AC off, or eco with relaxed targets (your choice)
- **Cheap rate (everything else):** pre-cools / pre-heats harder while power is cheap
- **Fan speed (incl. auto), swing, and left/right louvers** can be set separately for cheap-rate and peak/eco
- **Windows open:** AC off immediately
- **Doors open:** AC off after a configurable delay (default 10 min)
- **Outdoor sensor:** prevents cooling when it's cool out and heating when it's warm out

## Install via HACS
1. HACS → ⋮ → **Custom repositories** → add this repo's URL, category **Integration**
2. Download **Smart AC Control**, restart Home Assistant
3. Settings → Devices & Services → **Add Integration** → *Smart AC Control*
4. Change anything later with **Configure** on the integration card

## Entities
- `switch.smart_ac_control_enabled` – master on/off
- `sensor.smart_ac_control_status` – current decision, reason, tariff period, effective targets

## Notes
Uses the `cool`, `heat` and `off` HVAC modes. Units that only expose `heat_cool` aren't supported yet.
