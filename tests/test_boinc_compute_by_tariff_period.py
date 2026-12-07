"""
Tests for boinc_compute_by_tariff_period.yaml

The blueprint switches the BOINC "Computing" switches on during the selected
tariff periods and off in every other period, on period changes, at Home
Assistant startup and when a computer comes back online.

Note: async_mock_service captures service calls without updating entity state,
so tests that chain several steps report the commanded state back through
hass.states.async_set, the way the integration would.
"""

import asyncio
from datetime import timedelta

import pytest
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

BLUEPRINT_PATH = "boinc_compute_by_tariff_period.yaml"

PERIOD_SENSOR = "sensor.electricity_period"
SWITCH_A = "switch.host_a_computing"
SWITCH_B = "switch.host_b_computing"

DEFAULT_INPUT = {
    "period_sensor": PERIOD_SENSOR,
    "compute_periods": ["P3"],
    "computing_switches": [SWITCH_A, SWITCH_B],
}


async def setup_blueprint(hass: HomeAssistant, config: dict | None = None) -> None:
    ok = await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": BLUEPRINT_PATH,
                    "input": config or DEFAULT_INPUT,
                }
            }
        },
    )
    assert ok
    await hass.async_block_till_done()


async def boot_with_blueprint(hass: HomeAssistant, config: dict | None = None) -> None:
    """Set the blueprint up while Home Assistant is starting.

    The start trigger only fires for automations enabled during startup, not
    for ones set up on a running instance or reloaded.
    """
    hass.set_state(CoreState.not_running)
    await setup_blueprint(hass, config)
    await hass.async_start()
    await settle(hass)


async def settle(hass: HomeAssistant) -> None:
    """Let pending callbacks run.

    async_block_till_done() cannot be used while the start branch is waiting
    for the sensor: it waits for the automation task, which is blocked on a
    timeout that never fires on its own under the frozen clock.
    """
    for _ in range(30):
        await asyncio.sleep(0)


@pytest.fixture(autouse=True)
def setup_entities(hass: HomeAssistant) -> None:
    hass.states.async_set(PERIOD_SENSOR, "P2")
    hass.states.async_set(SWITCH_A, "off")
    hass.states.async_set(SWITCH_B, "off")


@pytest.fixture
def turn_on_calls(hass: HomeAssistant):
    return async_mock_service(hass, "switch", "turn_on")


@pytest.fixture
def turn_off_calls(hass: HomeAssistant):
    return async_mock_service(hass, "switch", "turn_off")


async def set_period(hass: HomeAssistant, period: str, **attrs) -> None:
    hass.states.async_set(PERIOD_SENSOR, period, attrs)
    await hass.async_block_till_done()


async def set_switch(hass: HomeAssistant, entity_id: str, state: str) -> None:
    hass.states.async_set(entity_id, state)
    await hass.async_block_till_done()


def targets(calls) -> list[list[str]]:
    return [sorted(call.data["entity_id"]) for call in calls]


# --- Period changes ---------------------------------------------------------


async def test_turns_switches_on_when_compute_period_starts(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    await setup_blueprint(hass)

    await set_period(hass, "P3")

    assert targets(turn_on_calls) == [[SWITCH_A, SWITCH_B]]
    assert turn_off_calls == []


async def test_turns_switches_off_when_compute_period_ends(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "P3")
    hass.states.async_set(SWITCH_A, "on")
    hass.states.async_set(SWITCH_B, "on")
    await setup_blueprint(hass)

    await set_period(hass, "P1")

    assert targets(turn_off_calls) == [[SWITCH_A, SWITCH_B]]
    assert turn_on_calls == []


async def test_uses_latest_period_across_changes(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    await setup_blueprint(hass)

    await set_period(hass, "P3")
    await set_switch(hass, SWITCH_A, "on")
    await set_switch(hass, SWITCH_B, "on")
    await set_period(hass, "P2")

    assert targets(turn_on_calls) == [[SWITCH_A, SWITCH_B]]
    assert targets(turn_off_calls) == [[SWITCH_A, SWITCH_B]]


async def test_change_between_non_compute_periods_is_a_no_op(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    await setup_blueprint(hass)

    await set_period(hass, "P1")

    assert turn_on_calls == []
    assert turn_off_calls == []


async def test_only_commands_switches_not_in_wanted_state(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    # Host A was set to "Run always" by hand and must be left alone.
    hass.states.async_set(SWITCH_A, "on")
    await setup_blueprint(hass)

    await set_period(hass, "P3")

    assert targets(turn_on_calls) == [[SWITCH_B]]


async def test_skips_unavailable_switches(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(SWITCH_A, "unavailable")
    await setup_blueprint(hass)

    await set_period(hass, "P3")

    assert targets(turn_on_calls) == [[SWITCH_B]]


async def test_does_nothing_when_all_switches_unavailable(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(SWITCH_A, "unavailable")
    hass.states.async_set(SWITCH_B, "unknown")
    await setup_blueprint(hass)

    await set_period(hass, "P3")

    assert turn_on_calls == []


async def test_ignores_period_sensor_going_unavailable(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "P3")
    hass.states.async_set(SWITCH_A, "on")
    hass.states.async_set(SWITCH_B, "on")
    await setup_blueprint(hass)

    await set_period(hass, "unavailable")
    await set_period(hass, "unknown")

    assert turn_on_calls == []
    assert turn_off_calls == []


async def test_applies_period_when_sensor_comes_back(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "unavailable")
    await setup_blueprint(hass)

    await set_period(hass, "P3")

    assert targets(turn_on_calls) == [[SWITCH_A, SWITCH_B]]


async def test_ignores_attribute_only_changes(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    # Host A computes in an expensive period, e.g. turned on by hand.
    hass.states.async_set(SWITCH_A, "on")
    await setup_blueprint(hass)

    await set_period(hass, "P2", friendly_name="Electricity period")

    assert turn_off_calls == []


# --- Inputs -----------------------------------------------------------------


async def test_supports_several_compute_periods(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "P1")
    await setup_blueprint(hass, {**DEFAULT_INPUT, "compute_periods": ["P2", "P3"]})

    await set_period(hass, "P2")

    assert targets(turn_on_calls) == [[SWITCH_A, SWITCH_B]]


async def test_supports_typed_in_periods(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    # Six-period tariffs such as 3.0TD are not among the listed options.
    hass.states.async_set(PERIOD_SENSOR, "P5")
    await setup_blueprint(hass, {**DEFAULT_INPUT, "compute_periods": ["P6"]})

    await set_period(hass, "P6")

    assert targets(turn_on_calls) == [[SWITCH_A, SWITCH_B]]


async def test_minimal_config_computes_in_p3(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    await setup_blueprint(
        hass,
        {"period_sensor": PERIOD_SENSOR, "computing_switches": [SWITCH_A]},
    )

    await set_period(hass, "P3")
    await set_switch(hass, SWITCH_A, "on")
    await set_period(hass, "P1")

    assert targets(turn_on_calls) == [[SWITCH_A]]
    assert targets(turn_off_calls) == [[SWITCH_A]]


# --- Computer back online ---------------------------------------------------


async def test_aligns_computer_coming_back_online(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    # Host B is computing by hand in an expensive period: it must be left
    # alone when host A comes back.
    hass.states.async_set(SWITCH_A, "unavailable")
    hass.states.async_set(SWITCH_B, "on")
    await setup_blueprint(hass)

    await set_switch(hass, SWITCH_A, "on")

    assert targets(turn_off_calls) == [[SWITCH_A]]
    assert turn_on_calls == []


async def test_computer_back_online_in_compute_period(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "P3")
    hass.states.async_set(SWITCH_A, "unknown")
    await setup_blueprint(hass)

    await set_switch(hass, SWITCH_A, "off")

    assert targets(turn_on_calls) == [[SWITCH_A]]


async def test_computer_back_online_in_wanted_state_is_a_no_op(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(SWITCH_A, "unavailable")
    await setup_blueprint(hass)

    await set_switch(hass, SWITCH_A, "off")

    assert turn_on_calls == []
    assert turn_off_calls == []


async def test_manual_switch_change_is_not_reverted(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    await setup_blueprint(hass)

    await set_switch(hass, SWITCH_A, "on")

    assert turn_off_calls == []


# --- Home Assistant start ---------------------------------------------------


async def test_applies_period_on_start(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "P3")

    await boot_with_blueprint(hass)

    assert targets(turn_on_calls) == [[SWITCH_A, SWITCH_B]]


async def test_start_in_non_compute_period_suspends_computing(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(SWITCH_A, "on")

    await boot_with_blueprint(hass)

    assert targets(turn_off_calls) == [[SWITCH_A]]


async def test_start_waits_for_period_sensor(
    hass: HomeAssistant, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "unavailable")

    await boot_with_blueprint(hass)
    assert turn_on_calls == []

    hass.states.async_set(PERIOD_SENSOR, "P3")
    await settle(hass)

    # One call from the start branch, one from the period trigger queued
    # behind it. Both target the same switches, which the mock never updates.
    assert targets(turn_on_calls)[0] == [SWITCH_A, SWITCH_B]
    assert turn_off_calls == []


async def test_start_gives_up_when_sensor_never_loads(
    hass: HomeAssistant, freezer, turn_on_calls, turn_off_calls
) -> None:
    hass.states.async_set(PERIOD_SENSOR, "unavailable")
    hass.states.async_set(SWITCH_A, "on")

    await boot_with_blueprint(hass)
    freezer.move_to(dt_util.now() + timedelta(minutes=6))
    async_fire_time_changed(hass)
    await settle(hass)

    assert turn_on_calls == []
    assert turn_off_calls == []
