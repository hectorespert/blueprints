# HomeAssistant Blueprints

Home Assistant blueprints collection.

## Available Blueprints

### 1. AC Sync Setpoint to Input Number (deprecated)

> [!WARNING]
> **Deprecated.** Use the
> [Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat)
> integration instead. See [Migrating to Versatile Thermostat](#migrating-to-versatile-thermostat).
> This blueprint is kept for existing setups but receives no new features.

Synchronizes the climate target temperature with an `input_number` helper. This allows remote/dashboard setpoint changes to become the base target used by the Follow Me automation.

**Use case:** When you want the Follow Me system to respect manual temperature adjustments from your AC remote or dashboard.

**Features:**
- Syncs climate setpoint to an input_number helper
- Configurable minimum change threshold to avoid unnecessary updates
- Optional stabilization delay to prevent oscillations
- Works as a bridge between physical AC remote and virtual Follow Me system

**Installation:**

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fhectorespert%2Fblueprints%2Fmain%2Fblueprints%2Fac_sync_setpoint_to_input_number.yaml)

Or manually: copy it to `<config>/blueprints/automation/hectorespert/ac_sync_setpoint_to_input_number.yaml`

---

### 2. Virtual Follow Me AC v1 (deprecated)

> [!WARNING]
> **Deprecated.** Use the
> [Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat)
> integration instead. See [Migrating to Versatile Thermostat](#migrating-to-versatile-thermostat).
> This blueprint is kept for existing setups but receives no new features.

Basic Follow Me system that adjusts AC setpoint based on the difference between an external sensor (user's actual location) and the AC's internal sensor. This compensates for spatial temperature variations.

**Use case:** Create a "follow me" experience where the AC adjusts to your actual comfort level, not just the room's temperature.

**Formula:**
```
setpoint = user_target - (external_temp - internal_temp) * gain
```

**Features:**
- Proportional offset calculation with configurable gain
- Offset clamping to prevent overcorrection
- Automatic rounding to 0.5°C increments
- Hysteresis threshold to prevent oscillations near setpoint
- Support for cool, heat, and heat_cool modes
- Works with external sensors and AC's internal temperature probe

**Installation:**

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fhectorespert%2Fblueprints%2Fmain%2Fblueprints%2Fac_follow_me.yaml)

Or manually: copy it to `<config>/blueprints/automation/hectorespert/ac_follow_me.yaml`

---

### 3. AC Evaporator Dry Cycle

Runs the indoor fan for a while after the AC is switched off, so the evaporator
dries instead of staying wet. This is the drying stage of the manufacturer
self-cleaning function, rebuilt as an automation.

**Use case:** manufacturers disable self-cleaning on multi-split installations.
Bosch Climate 3000i, for instance, lists *Self-cleaning (I clean)* among the
functions turned off when the indoor unit shares an outdoor unit, together with
ECO and GEAR, Silent Mode, manual operation, refrigerant leak detection and
1 W standby.

**Features:**
- Triggered when the AC is switched off, by a button, or both
- Safe to run on a multi-split while other rooms are working: `fan_only` runs
  the indoor fan alone, requesting no refrigerant and imposing no mode on the
  shared outdoor unit
- Skips the cycle after heating, where there is no condensate to dry
- Leaves the unit alone if somebody takes control while it is drying
- Only uses `fan_only` and `off`, so it never collides with Follow Me

**Installation:**

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fhectorespert%2Fblueprints%2Fmain%2Fblueprints%2Fac_evaporator_dry_cycle.yaml)

Or manually: copy it to `<config>/blueprints/automation/hectorespert/ac_evaporator_dry_cycle.yaml`

---

### 4. AC Virtual iClean

Full self-cleaning cycle, driven from a button: freeze the evaporator at the
lowest setpoint with a slow fan, stop so the ice thaws and washes dirt down the
drain, then dry the coil at full fan speed and leave the unit off.

**Use case:** a deep clean on installations where the manufacturer function is
unavailable.

**Cycle:**
```
freeze (cool @ min setpoint, slow fan) → thaw (off) → dry (fan_only, fast fan) → off
```

**Features:**
- Manual only: the cycle takes the unit out of service for around 35 minutes
- Multi-split interlock: refuses to start while another indoor unit claims a
  mode (cooling, heating, dehumidifying, auto), because the freeze stage
  imposes cooling on the shared outdoor unit. A sibling merely running its fan
  does not block it
- The freeze stage re-checks its siblings once a minute and cuts itself short
  if another room claims a mode meanwhile, then carries on to thaw and dry
- Disables rival automations (Follow Me, schedules) while it runs and
  re-enables them on every path out of the cycle
- Unwinds cleanly at any stage boundary if somebody takes control
- `mode: single`, so pressing the button twice does not stack two cycles

**Limitations, worth reading before use:**
- **Frosting is not guaranteed.** The compressor is shared between indoor
  units and its capacity is split, so the freeze stage is milder than the
  manufacturer one.
- **No disinfection stage.** Heating the evaporator to the temperature the
  manufacturer cycle reaches is not possible through climate services.
- **Keep `freeze_minutes` moderate.** A long freeze on a unit with a slow drain
  can overflow the condensate tray.

If you only care about preventing mould and stale smells, the Evaporator Dry
Cycle blueprint gets most of the benefit with none of these caveats.

**Pairing with Follow Me:** the freeze stage drives the setpoint on purpose, so
list the Follow Me automation for this unit under **Automations to disable
during the cycle**. iClean switches them off before it touches the AC and back
on when it finishes. This works for any automation that drives the AC, not just
ones built from these blueprints.

The re-enable step sits at the top level of the sequence, so it is reached on
every path inside the cycle: a normal finish, a freeze cut short by a busy
sibling, or you taking over the unit. Every climate command carries
`continue_on_error`, so a unit rejecting a mode or an integration timing out
degrades the cycle rather than aborting it with the automations still off.

**The one gap:** if Home Assistant restarts mid-cycle, the sequence never
reaches the re-enable step and those automations stay disabled until you turn
them back on. They appear greyed out in the UI, so it is visible. There is
deliberately no automatic recovery on startup, because that would also
re-enable automations you had disabled by hand.

**Installation:**

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fhectorespert%2Fblueprints%2Fmain%2Fblueprints%2Fac_virtual_iclean.yaml)

Or manually: copy it to `<config>/blueprints/automation/hectorespert/ac_virtual_iclean.yaml`

---

### 5. AC Dehumidify on High Humidity

Puts the AC in dry mode when humidity rises above a threshold during a time
window, and switches it off once the air is dry enough or the window ends.

**Use case:** dehumidifying a living room overnight without leaving the AC
running all night, and without fighting someone who is using it.

**Features:**
- Start and stop thresholds (70 % and 60 % by default) form a hysteresis band,
  so the AC does not toggle around a single value
- Time window (00:00 to 08:00 by default), which may cross midnight
- If the room is already humid when the window opens, dehumidifying starts
  right away instead of waiting for the threshold to be crossed again
- Re-checks on Home Assistant startup, so a restart during the window is not
  missed. It waits up to 5 minutes for the sensor and the AC to finish loading
- Minimum temperature (18 °C by default): dry mode cools the room, so it does
  not start below it and stops if the room cools down below it. Uses a
  dedicated temperature sensor if given, or the AC's own reading. A missing
  reading does not block dehumidifying
- Only starts an AC that is off, and only switches off an AC in dry mode: a
  unit cooling or heating is left alone
- The stop threshold and the minimum temperature apply at any time of day, so
  a dry run that outlives the window still ends when the air is dry or the
  room gets cold
- Optional fan mode for dry mode, e.g. a low or silent speed at night. It is
  sent 3 seconds after the mode change, since some units drop commands that
  arrive while they are still switching mode

**Installation:**

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fhectorespert%2Fblueprints%2Fmain%2Fblueprints%2Fac_dehumidify_on_high_humidity.yaml)

Or manually: copy it to `<config>/blueprints/automation/hectorespert/ac_dehumidify_on_high_humidity.yaml`

---

### 6. BOINC Compute by Tariff Period

Lets BOINC compute only during the cheap periods of a time-of-use electricity
tariff (P3 by default) and suspends it in every other period. Uses the
"Computing" switch of each computer from the
[BOINC integration](https://github.com/hectorespert/ha-boinc) (0.5.0 or later).

**Use case:** volunteer computing on several machines without paying peak
prices for it.

**Features:**
- Switching on sets BOINC to "Run based on preferences", so BOINC's own
  preferences (e.g. not computing while the computer is in use) still apply.
  Switching off sets "Suspend": a hard stop, work since the last checkpoint is
  computed again on resume
- Only commands switches that are not already in the wanted state, so a
  computer set to "Run always" by hand is left alone in a cheap period
- Applies the current period when Home Assistant starts, waiting up to
  5 minutes for the period sensor to load
- Aligns a computer as soon as it comes back online, without touching the
  others
- Ignores the period sensor going `unavailable` or `unknown`

**Installation:**

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fraw.githubusercontent.com%2Fhectorespert%2Fblueprints%2Fmain%2Fblueprints%2Fboinc_compute_by_tariff_period.yaml)

Or manually: copy it to `<config>/blueprints/automation/hectorespert/boinc_compute_by_tariff_period.yaml`

---

## Migrating to Versatile Thermostat

The Follow Me pair (AC Sync Setpoint to Input Number + Virtual Follow Me AC v1)
is deprecated in favour of the
[Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat)
integration, which covers both with one `over_climate` thermostat per indoor
unit:

| Blueprint | Versatile Thermostat equivalent |
|-----------|---------------------------------|
| Virtual Follow Me AC v1 | Self-regulation (`auto_regulation_mode`), optionally using the device's internal temperature |
| AC Sync Setpoint to Input Number | *Follow underlying temperature change* |
| `input_number` target helper | The thermostat's own target temperature |

On top of that it adds presets, a safety mode when the external sensor stops
reporting, automatic fan speed, and window, presence and power management.

To migrate:

1. Create an `over_climate` Versatile Thermostat for each indoor unit, using
   the external sensor as its room temperature sensor.
2. Enable self-regulation and *Follow underlying temperature change*.
3. **Delete or disable both Follow Me automations for that unit.** Leaving them
   on makes them fight the thermostat over the same AC setpoint.
4. The `input_number` target helper is no longer needed.

### Multi-split installations

One outdoor unit with several indoor units needs **one automation per indoor
unit**, for every blueprint you use.

Only **AC Virtual iClean** has an **Other indoor units** input, because its
freeze stage puts the unit into cooling and that imposes a mode on the shared
outdoor unit. Fill it with the remaining `climate` entities. The cycle then
refuses to start while any of them is cooling, heating, dehumidifying or in
auto, and the freeze stage keeps re-checking once a minute so a room that
starts heating mid-cycle cuts the freeze short instead of fighting it.

**AC Evaporator Dry Cycle** has no such input on purpose. It only uses
`fan_only`, which runs the indoor fan without requesting refrigerant, so it
cannot conflict with another room. Gating it on idle siblings would mean it
almost never ran: a unit is normally switched off while the rest of the house
keeps working.

---

## Tests

Run tests with pip in a local virtual environment:

1. Create and activate a virtual environment.
2. Install dependencies from requirements-test.txt.
3. Run pytest.

Example:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-test.txt
pytest -q
```
