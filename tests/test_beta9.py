"""Beta 9: the ReSpool contract, and a report from 2.9.13-beta.2
(ACCEPTANCE.md D41-D42).

Each test is named after the item and point it accepts. Job records and
pushed messages run through anycubic-cloud-client's own parsers. D34 is not
specified yet and has no test here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from anycubic_cloud_client import Job as CloudJob, parse_cloud_message
from anycubic_lan import AceSlot
from homeassistant.components.sensor import SensorStateClass
from homeassistant.const import STATE_UNAVAILABLE, UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anycubic_cloud import (
    cloud_state,
    number as number_platform,
    sensor as sensor_platform,
)
from custom_components.anycubic_cloud.const import DOMAIN
from custom_components.anycubic_cloud.filament import grams_from_length, remaining_grams
from custom_components.anycubic_cloud.model import (
    ELAPSED_LIMIT_MARGIN,
    CloudData,
    Printer,
    elapsed_limit,
    polled_elapsed,
    slot_attributes,
)

from . import cloud_payloads as cp, payloads
from .cloud_fakes import FakeCloud
from .conftest import MockPrinter, account_entry, lan_entry, setup_entry
from .test_ledger import make_printer

# == D42: a job list figure longer than the job has existed is unknown =================

NOW = 1_800_000_000
"""The clock every D42 test sets: Unix seconds."""
MINUTE = 60


def _cloud_printer() -> Printer:
    printer = make_printer()
    printer.source = "cloud"
    printer.cloud = CloudData()
    printer.clock = lambda: NOW
    return printer


def _record(
    top_level: int | None,
    *,
    task: int = cp.JOB_ID,
    settings_time: int | None = None,
    age: int | None = None,
    span: int | None = None,
    **changes: Any,
) -> dict[str, Any]:
    """A job-list record. ``age``: created that many minutes before ``NOW``,
    still running (``end_time`` 0). ``span``: finished, ``create_time`` to
    ``end_time`` that many minutes, an hour before ``NOW``."""
    settings: dict[str, Any] = {"curr_layer": 3, "state": "printing"}
    if settings_time is not None:
        settings["print_time"] = settings_time
    times: dict[str, Any] = {}
    if age is not None:
        times = {"create_time": NOW - age * MINUTE, "end_time": 0}
    if span is not None:
        end = NOW - 60 * MINUTE
        times = {
            "create_time": end - span * MINUTE,
            "end_time": end,
            "print_status": 2,
        }
    return cp.job(
        id=task,
        print_time=top_level,
        settings=json.dumps(settings),
        **(times | changes),
    )


def _poll_job(printer: Printer, record: dict[str, Any]) -> None:
    cloud_state.apply_job(printer, CloudJob.from_data(record), None)


def _push(printer: Printer, minutes: int, task: int = cp.JOB_ID) -> None:
    message = parse_cloud_message(
        cp.topic("print"),
        cp.mqtt(
            "print",
            "start",
            "printing",
            {"taskid": task, "print_time": minutes, "progress": 1},
        ),
    )
    assert message is not None
    cloud_state.apply_message(printer, message)


def test_d42_running_record_heating_reads_unknown_then_a_pushed_report() -> None:
    """The report's running record: created 4 minutes ago, no
    ``settings.print_time``, top-level 967. Unknown, then 2 after a pushed
    report of 2; a later refresh of the same record changes nothing."""
    printer = _cloud_printer()
    _poll_job(printer, _record(967, age=4))
    assert printer.job is not None
    assert printer.job_elapsed_minutes is None
    _poll_job(printer, _record(967, age=4))
    assert printer.job_elapsed_minutes is None
    _push(printer, 2)
    assert printer.job_elapsed_minutes == 2
    _poll_job(printer, _record(967, age=5))
    assert printer.job_elapsed_minutes == 2


def test_d42_running_record_heating_reads_unknown_then_a_settings_figure() -> None:
    """Separately: unknown, then 2 after a poll whose ``settings.print_time``
    is 2 (as for a new job, unknown being no figure held)."""
    printer = _cloud_printer()
    _poll_job(printer, _record(967, age=4))
    assert printer.job_elapsed_minutes is None
    _poll_job(printer, _record(967, age=5, settings_time=2))
    assert printer.job_elapsed_minutes == 2
    _poll_job(printer, _record(967, age=6))
    assert printer.job_elapsed_minutes == 2


@pytest.mark.parametrize(
    ("top_level", "span", "expected"),
    [
        (1571, 378, None),  # second row of the report's table
        (1561, 380, None),
        (1184, 379, None),
        (3358, 380, None),
        (369, 380, 369),
        (51, 58, 51),
        (264, 271, 264),
    ],
)
def test_d42_finished_records_of_the_report(
    top_level: int, span: int, expected: int | None
) -> None:
    """Finished records without ``settings.print_time``: the top-level
    figure only if it fits between ``create_time`` and ``end_time``."""
    printer = _cloud_printer()
    _poll_job(printer, _record(top_level, span=span))
    assert printer.job_elapsed_minutes == expected


@pytest.mark.parametrize("create_time", [0, -5, None])
def test_d42_no_usable_create_time_is_not_limited(create_time: int | None) -> None:
    """``create_time`` 0, below 0 or absent: the top-level figure, as today."""
    printer = _cloud_printer()
    record = _record(967)
    if create_time is None:
        del record["create_time"]
    else:
        record["create_time"] = create_time
    _poll_job(printer, record)
    assert printer.job_elapsed_minutes == 967


def test_d42_the_limits_edge() -> None:
    """The limit is the whole minutes of the record's life plus 3: a figure
    equal to it is kept, one minute over it is unknown."""
    age = 10
    limit = age + ELAPSED_LIMIT_MARGIN
    record = _record(limit, age=age)
    record["create_time"] -= 59  # 10 min 59 s: still 10 whole minutes
    assert elapsed_limit(CloudJob.from_data(record), NOW) == limit
    printer = _cloud_printer()
    _poll_job(printer, record)
    assert printer.job_elapsed_minutes == limit
    over = _cloud_printer()
    record["print_time"] = limit + 1
    _poll_job(over, record)
    assert over.job_elapsed_minutes is None
    # A finished record: end_time, not now, bounds it.
    assert elapsed_limit(CloudJob.from_data(_record(1, span=58)), NOW) == 61
    # The server's clock ahead of Home Assistant's: never below the margin.
    ahead = CloudJob.from_data(_record(1, age=-2))
    assert elapsed_limit(ahead, NOW) == ELAPSED_LIMIT_MARGIN


def test_d42_the_clock_is_the_printers() -> None:
    """ "Now" is the printer's settable clock, not the wall clock."""
    printer = _cloud_printer()
    printer.clock = lambda: NOW + 1000 * MINUTE
    _poll_job(printer, _record(967, age=4))  # 1004 minutes old by this clock
    assert printer.job_elapsed_minutes == 967


def test_d42_settings_and_pushed_figures_are_never_limited() -> None:
    printer = _cloud_printer()
    _poll_job(printer, _record(967, age=4, settings_time=900))
    assert printer.job_elapsed_minutes == 900
    choice = polled_elapsed(
        CloudJob.from_data(_record(967, age=4, settings_time=900)), NOW
    )
    assert (choice.minutes, choice.from_settings, choice.unknown) == (900, True, False)
    pushed = _cloud_printer()
    _poll_job(pushed, _record(967, age=4))
    _push(pushed, 950)
    assert pushed.job_elapsed_minutes == 950


def test_d42_over_the_limit_mid_job_is_unknown_and_holds_nothing() -> None:
    """A job never seen over MQTT reading the top-level figure: a figure over
    the limit makes it unknown, and the next figure is taken as for a new
    job, even one below the last."""
    printer = _cloud_printer()
    _poll_job(printer, _record(5, age=6))
    assert printer.job_elapsed_minutes == 5
    _poll_job(printer, _record(967, age=7))
    assert printer.job_elapsed_minutes is None
    _poll_job(printer, _record(4, age=7))
    assert printer.job_elapsed_minutes == 4
    _poll_job(printer, _record(967, age=8))
    assert printer.job_elapsed_minutes is None
    _poll_job(printer, _record(None, age=8))  # no figure: still unknown
    assert printer.job_elapsed_minutes is None


def test_d42_rest_of_d39_unchanged() -> None:
    """Once the printer has given the time, the top-level figure, over the
    limit or not, no longer counts; a new task id starts from its own."""
    printer = _cloud_printer()
    _poll_job(printer, _record(967, age=4, settings_time=3))
    _poll_job(printer, _record(967, age=5))
    assert printer.job_elapsed_minutes == 3
    _push(printer, 4)
    _poll_job(printer, _record(967, age=5))
    assert printer.job_elapsed_minutes == 4
    _poll_job(printer, _record(967, task=cp.JOB_ID + 1, age=1))
    assert printer.job_elapsed_minutes is None
    _poll_job(printer, _record(2, task=cp.JOB_ID + 2, age=1))
    assert printer.job_elapsed_minutes == 2


def test_d42_remaining_time_and_lifetime_untouched() -> None:
    printer = _cloud_printer()
    _poll_job(printer, _record(967, age=4, remain_time=42))
    assert printer.job_elapsed_minutes is None
    assert printer.job_remaining_minutes == 42


async def _settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def _poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.runtime_data.cloud._next_due = None
    await entry.runtime_data.primary.async_refresh()
    await _settle(hass)


async def test_d42_through_home_assistant(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The sensor itself has no value, never 0, then the pushed figure.

    A sensor with no value shows as unavailable, never Home Assistant's
    ``unknown`` (BEHAVIOUR §0.3, as D33's "unknown (not 0)"; B9-Q1). The
    job's other sensors stay available: it is the figure that is unknown,
    not the printer."""
    cloud.jobs = [_record(51, span=58)]
    cloud.printers[cp.PRINTER_ID]["is_printing"] = 2  # busy: no start refresh
    entry = await setup_entry(
        hass,
        account_entry(options={**account_entry().options, "mqtt_connect_mode": 4}),
    )
    entry.runtime_data.primary.printer.clock = lambda: NOW
    sensor = "sensor.kobra_s1_cloud_job_time_elapsed"
    cloud.jobs = [_record(967, task=cp.JOB_ID + 1, age=4)]
    await _poll(hass, entry)
    assert hass.states.get(sensor).state == STATE_UNAVAILABLE
    assert hass.states.get(sensor).state != "0"
    remaining = "sensor.kobra_s1_cloud_job_time_remaining"
    assert hass.states.get(remaining).state == "42"
    cloud.feed(
        cp.mqtt(
            "print",
            "start",
            "printing",
            {"taskid": cp.JOB_ID + 1, "print_time": 2},
        )
    )
    await _settle(hass)
    assert hass.states.get(sensor).state == "2"
    await _poll(hass, entry)
    assert hass.states.get(sensor).state == "2"


# == D41: a per-slot usage contract for the ReSpool integration =======================

FINISHED = {"state": "finished", "print_status": 2}
LENGTH = 3000  # mm
RESPOOL_SKU = "PLA-A1B2C3"
"""What the ReSpool app writes on a tag: ``<BASE>-<UID6>``."""


def _second_box(loaded_slot: int = -1) -> dict[str, Any]:
    return payloads.box(
        1,
        model_id=40002,
        loaded_slot=loaded_slot,
        slots=[payloads.slot(index, sku=f"HS{index}") for index in range(4)],
    )


async def _respool_entry(
    hass: HomeAssistant, printer: MockPrinter, *boxes: dict[str, Any]
) -> MockConfigEntry:
    """A LAN entry whose per-slot entities ReSpool reads are enabled."""
    printer.connect_payloads[1] = payloads.ace(
        *(boxes or (payloads.box(0, loaded_slot=0),))
    )
    entry = lan_entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for number in range(1, 9):
        for domain, key in (
            ("sensor", f"ace_slot_{number}_filament_used"),
            ("sensor", f"ace_slot_{number}_filament_remaining"),
            ("number", f"ace_slot_{number}_spool_weight"),
        ):
            registry.async_get_or_create(
                domain,
                DOMAIN,
                f"{payloads.MAC_UID}-{key}",
                config_entry=entry,
                suggested_object_id=key,
            )
    return await setup_entry(hass, entry)


async def _lan_feed(hass: HomeAssistant, printer: MockPrinter, *items: Any) -> None:
    for item in items:
        printer.client.feed(item)
    await _settle(hass)


async def _lan_print(hass: HomeAssistant, printer: MockPrinter, length: float) -> None:
    def job(usage: float, **changes: Any) -> dict[str, Any]:
        return payloads.job(task_id="-1", supplies_usage=usage, **changes)

    await _lan_feed(
        hass,
        printer,
        payloads.info(project=job(0, progress=1)),
        payloads.info(project=job(length / 2, progress=50)),
        payloads.info(project=job(length, progress=100, **FINISHED)),
        payloads.info(project=None),
    )


def _value(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


async def test_d41_filament_used_exists_for_every_slot(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """Slots 1-4 and 5-8: the 2.x unique id, grams, total increasing,
    disabled by default, on the slot's own ACE device."""
    entry = lan_entry()
    printer.connect_payloads[1] = payloads.ace(payloads.box(0), _second_box())
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    devices = set()
    for number in range(1, 9):
        key = f"ace_slot_{number}_filament_used"
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{payloads.MAC_UID}-{key}"
        )
        assert entity_id is not None, key
        item = registry.async_get(entity_id)
        assert item is not None
        assert item.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert item.unit_of_measurement == UnitOfMass.GRAMS
        assert item.capabilities == {"state_class": SensorStateClass.TOTAL_INCREASING}
        sibling = registry.async_get_entity_id(
            "sensor",
            DOMAIN,
            f"{payloads.MAC_UID}-ace_slot_{number}_filament_remaining",
        )
        assert sibling is not None
        assert registry.async_get(sibling).device_id == item.device_id  # type: ignore[union-attr]
        devices.add((number <= 4, item.device_id))
    assert len(devices) == 2  # one ACE device per unit


async def test_d41_filament_used_steps_once_when_a_charge_is_settled(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """One step at the end of the job, of the charged grams; back to 0 for
    another reel (D33's tests cover the rest of its life)."""
    await _respool_entry(hass, printer)
    used = "sensor.ace_slot_1_filament_used"
    assert _value(hass, used) == "0.0"
    readings = []
    await _lan_feed(
        hass,
        printer,
        payloads.info(project=payloads.job(task_id="-1", supplies_usage=0)),
    )
    for usage in (1000, 2000, LENGTH):
        await _lan_feed(
            hass,
            printer,
            payloads.info(project=payloads.job(task_id="-1", supplies_usage=usage)),
        )
        readings.append(_value(hass, used))
    assert readings == ["0.0", "0.0", "0.0"]
    await _lan_feed(
        hass,
        printer,
        payloads.info(
            project=payloads.job(task_id="-1", supplies_usage=LENGTH, **FINISHED)
        ),
        payloads.info(project=None),
    )
    grams = round(grams_from_length(LENGTH, "PLA"), 1)
    assert float(_value(hass, used)) == grams
    other = [payloads.slot(i) for i in range(4)]
    other[0] = payloads.slot(0, color=[9, 9, 9], sku="OTHER")
    await _lan_feed(hass, printer, payloads.ace(payloads.box(0, slots=other)))
    assert _value(hass, used) == "0.0"


async def test_d41_an_unattributed_job_moves_nothing(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """No slot loaded and none seen feeding: the job cannot be attributed
    (BEHAVIOUR §3.5), so no slot's counter moves."""
    await _respool_entry(hass, printer, payloads.box(0, loaded_slot=-1), _second_box())
    await _lan_print(hass, printer, LENGTH)
    for number in range(1, 9):
        assert _value(hass, f"sensor.ace_slot_{number}_filament_used") == "0.0"
    # The store holds no charge either.
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    pid = entry.runtime_data.primary.printer_id
    slots = entry.runtime_data.primary.ledger.data["printers"][str(pid)]["slots"]
    assert all(not slot.get("filament_used_g") for slot in slots.values()), slots


@pytest.mark.parametrize(("number", "box_slot"), [(1, 0), (2, 1), (6, 1)])
async def test_d41_slot_sensor_attributes(
    hass: HomeAssistant, printer: MockPrinter, number: int, box_slot: int
) -> None:
    """``slot``, ``sku``, ``color_hex``, ``colors_hex``, ``spool_loaded``:
    names and types, the tag's SKU as it is, on both units."""
    first = [payloads.slot(i) for i in range(4)]
    second = [payloads.slot(i, sku=f"HS{i}") for i in range(4)]
    target = first if number <= 4 else second
    target[box_slot] = payloads.slot(
        box_slot, sku=RESPOOL_SKU, color=[18, 52, 86], status=5
    )
    await setup_entry(
        hass,
        _with_ace(
            printer,
            payloads.box(0, slots=first),
            payloads.box(1, model_id=40002, slots=second),
        ),
    )
    state = hass.states.get(f"sensor.anycubic_kobra_s1_ace_slot_{number}")
    if state is None:  # the second unit's device gives another prefix
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{payloads.MAC_UID}-ace_slot_{number}"
        )
        assert entity_id is not None
        state = hass.states.get(entity_id)
    assert state is not None
    attrs = state.attributes
    assert {"slot", "sku", "color_hex", "colors_hex", "spool_loaded"} <= set(attrs)
    assert attrs["slot"] == number  # the key's N, 1-8 across units (B9-A1)
    assert type(attrs["slot"]) is int
    assert attrs["sku"] == RESPOOL_SKU
    assert attrs["color_hex"] == "#123456"
    assert attrs["colors_hex"] == ["#123456"]
    assert attrs["spool_loaded"] is True
    # Another slot: not loaded, a blank SKU reads null.
    others = [n for n in range(1, 5) if n != box_slot + 1]
    for other in others[:1]:
        target[other - 1] = payloads.slot(other - 1, sku="", status=4)
    await _lan_feed(
        hass,
        printer,
        payloads.ace(
            payloads.box(0, slots=first),
            payloads.box(1, model_id=40002, slots=second),
        ),
    )
    offset = 0 if number <= 4 else 4
    registry = er.async_get(hass)
    other_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{payloads.MAC_UID}-ace_slot_{others[0] + offset}"
    )
    assert other_id is not None
    other_attrs = hass.states.get(other_id).attributes  # type: ignore[union-attr]
    assert other_attrs["sku"] is None
    assert other_attrs["spool_loaded"] is False
    assert isinstance(other_attrs["color_hex"], str)
    assert isinstance(other_attrs["colors_hex"], list)


def _with_ace(printer: MockPrinter, *boxes: dict[str, Any]) -> MockConfigEntry:
    printer.connect_payloads[1] = payloads.ace(*boxes)
    return lan_entry()


@pytest.mark.parametrize("number", [1, 6])
async def test_d41_spool_weight_through_the_service(
    hass: HomeAssistant, printer: MockPrinter, number: int
) -> None:
    """``number.set_value`` (the call the UI makes) sets the weight the
    slot's remaining grams are worked out from, before and after a charge,
    and the ledger keeps it."""
    box_slot = (number - 1) % 4
    first = payloads.box(0, loaded_slot=box_slot if number <= 4 else -1)
    second = payloads.box(
        1,
        model_id=40002,
        loaded_slot=box_slot if number > 4 else -1,
        slots=[payloads.slot(i, sku=f"HS{i}") for i in range(4)],
    )
    entry = await _respool_entry(hass, printer, first, second)
    registry = er.async_get(hass)

    def entity(platform: str, key: str) -> str:
        entity_id = registry.async_get_entity_id(
            platform, DOMAIN, f"{payloads.MAC_UID}-ace_slot_{number}_{key}"
        )
        assert entity_id is not None
        return entity_id

    weight, remaining, used = (
        entity("number", "spool_weight"),
        entity("sensor", "filament_remaining"),
        entity("sensor", "filament_used"),
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": weight, "value": 750}, blocking=True
    )
    await _settle(hass)
    assert _value(hass, weight) == "750.0"
    assert _value(hass, remaining) == "750.0"
    await _lan_print(hass, printer, LENGTH)
    pid = entry.runtime_data.primary.printer_id
    ledger = entry.runtime_data.primary.ledger
    slot = ledger.data["printers"][str(pid)]["slots"][str(number - 1)]
    grams = slot["filament_used_g"]
    assert grams > 0
    assert float(_value(hass, used)) == round(grams, 1)
    assert float(_value(hass, remaining)) == remaining_grams(750, grams)
    await hass.services.async_call(
        "number", "set_value", {"entity_id": weight, "value": 333}, blocking=True
    )
    await _settle(hass)
    assert _value(hass, weight) == "333.0"
    assert float(_value(hass, remaining)) == remaining_grams(333, grams)
    assert float(_value(hass, used)) == round(grams, 1)  # the counter stays
    assert slot["spool_weight_g"] == 333  # kept in the ledger


def _contract_rows() -> dict[str, list[str]]:
    text = (Path(__file__).parents[1] / "docs" / "COMPAT.md").read_text("utf-8")
    section = text.split("### 3.4 Public contract")[1].split("\n## ")[0]
    rows: dict[str, list[str]] = {}
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[0].startswith("`"):
            rows[cells[0].strip("`")] = cells[1:]
    return rows


def test_d41_the_public_contract_is_in_compat() -> None:
    """COMPAT §3.4 lists the three, and says what the code does: for every
    slot 1-8 the key exists with that platform, unit, state class and
    default; the five attribute names are the slot sensor's."""
    rows = _contract_rows()
    assert {
        "ace_slot_N_filament_used",
        "ace_slot_N",
        "ace_slot_N_spool_weight",
        "slot",
        "sku",
        "color_hex",
        "colors_hex",
        "spool_loaded",
    } <= set(rows)
    descriptions: dict[str, Any] = {
        d.key: ("sensor", d) for d in sensor_platform.SENSORS
    } | {d.key: ("number", d) for d in number_platform.NUMBERS}
    for number in range(1, 9):
        for family in (
            "ace_slot_N_filament_used",
            "ace_slot_N",
            "ace_slot_N_spool_weight",
        ):
            platform, unit, state_class, enabled = rows[family][:4]
            found, description = descriptions[family.replace("N", str(number))]
            assert found == platform
            assert (description.native_unit_of_measurement or "") == unit.strip("`")
            state = getattr(description, "state_class", None) or ""
            assert str(state).replace("_", " ") == state_class
            assert description.entity_registry_enabled_default is (enabled == "yes")
    attributes = slot_attributes(AceSlot(index=0, color=(1, 2, 3)), 0)
    for name in ("slot", "sku", "color_hex", "colors_hex", "spool_loaded"):
        assert name in attributes


async def test_d41_b9_a1_slot_is_the_keys_number(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """B9-A1: ``ace_slot_N`` reads ``slot: N`` for every N in 1-8 (``ace_slot_6``
    reads 6, not 2; ``ace_slot_2`` reads 2), while the units' ``spool_info``
    keeps counting 1-4 per unit, as the card reads it."""
    await setup_entry(
        hass,
        _with_ace(
            printer,
            payloads.box(0),
            payloads.box(
                1,
                model_id=40002,
                slots=[payloads.slot(i, sku=f"HS{i}") for i in range(4)],
            ),
        ),
    )
    registry = er.async_get(hass)
    for number in range(1, 9):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{payloads.MAC_UID}-ace_slot_{number}"
        )
        assert entity_id is not None
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.attributes["slot"] == number, entity_id
    for key in ("ace_spools", "secondary_ace_spools"):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{payloads.MAC_UID}-{key}"
        )
        assert entity_id is not None
        state = hass.states.get(entity_id)
        assert state is not None
        assert [s["slot"] for s in state.attributes["spool_info"]] == [1, 2, 3, 4]
