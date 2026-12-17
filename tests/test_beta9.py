"""Beta 9: the ReSpool contract, and a report from 2.9.13-beta.2
(ACCEPTANCE.md D41-D42).

Each test is named after the item and point it accepts. Job records and
pushed messages run through anycubic-cloud-client's own parsers. D34 is not
specified yet and has no test here.
"""

from __future__ import annotations

import json
from typing import Any

from anycubic_cloud_client import Job as CloudJob, parse_cloud_message
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anycubic_cloud import cloud_state
from custom_components.anycubic_cloud.model import (
    ELAPSED_LIMIT_MARGIN,
    CloudData,
    Printer,
    elapsed_limit,
    polled_elapsed,
)

from . import cloud_payloads as cp
from .cloud_fakes import FakeCloud
from .conftest import account_entry, setup_entry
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
