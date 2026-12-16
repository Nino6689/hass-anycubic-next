"""Beta 8: reports from the 2.x and 3.0 betas (ACCEPTANCE.md D37-D40).

Each test is named after the item and point it accepts. Records and
messages run through the libraries' own parsers: anycubic-cloud-client for
the cloud's printer record (E6), printer list (E4), job list and MQTT, and
anycubic-lan for LAN reports. D34 is not specified yet and has no test here.
"""

from __future__ import annotations

import dataclasses
import json
import logging
from typing import Any, TypedDict
from unittest.mock import patch

from anycubic_cloud_client import (
    Job as CloudJob,
    PaintInfo,
    PrinterDetail,
    PrinterSummary,
    ServiceUnavailableError,
    parse_cloud_message,
)
from anycubic_lan import AceBox
from homeassistant.config_entries import SOURCE_DHCP, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anycubic_cloud import (
    cloud_state,
    entity as entity_module,
    owned_by_entry_alone,
)
from custom_components.anycubic_cloud.const import DOMAIN
from custom_components.anycubic_cloud.entity import (
    Device,
    device_fields,
    device_info,
    device_info_fields,
)
from custom_components.anycubic_cloud.filament import (
    density,
    drying_profile,
    grams_from_length,
    is_abrasive,
)
from custom_components.anycubic_cloud.identity import ace_identifier
from custom_components.anycubic_cloud.ledger import FilamentLedger
from custom_components.anycubic_cloud.model import (
    CloudData,
    Printer,
    material_family,
    paint_slot_map,
    paint_slot_pins,
)

from . import cloud_payloads as cp, payloads
from .cloud_fakes import FakeCloud
from .conftest import (
    MockPrinter,
    account_entry,
    find_device,
    lan_entry,
    setup_entry,
)
from .test_ledger import PID, feed, make_printer

HS = "PLA High Speed"


async def _settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def _poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.runtime_data.cloud._next_due = None
    await entry.runtime_data.primary.async_refresh()
    await _settle(hass)


# == D37: a second ACE is read from the printer list ==================================

# hass-anycubic #51 (Kobra 4 + two ACE 2 Pro), ids 0 and 1 as the item asks.
FIRST_UNIT_COLOURS = ([241, 240, 237], [225, 6, 0], [62, 85, 171], [61, 178, 78])
SECOND_UNIT_COLOURS = ([255, 115, 56], [33, 39, 33], [253, 219, 39], [61, 178, 78])


def _unit(box_id: int, loaded_slot: int, colours: Any, **changes: Any) -> dict:
    """One ACE 2 Pro as the cloud gives it; no slot in status 5."""
    return {
        "id": box_id,
        "status": 1,
        "temp": 26,
        "humidity": 30 + box_id,
        "model_id": 40002,
        "auto_feed": 1,
        "loaded_slot": loaded_slot,
        "feed_status": {"code": 200, "type": -1, "current_status": -1},
        "drying_status": {"status": 0, "target_temp": 0, "duration": 0},
        "slots": [
            {
                "index": index,
                "sku": f"HS{box_id}{index}",
                "type": HS,
                "color": colour,
                "status": 4,
                "edit_status": 1,
            }
            for index, colour in enumerate(colours)
        ],
    } | changes


def _two_unit_record(printer_id: int = cp.PRINTER_ID, **changes: Any) -> dict:
    """E6: ``multi_color_box`` an object for unit 0, two version entries,
    ``max_box_num`` 2."""
    record = cp.detail(printer_id, **changes)
    version = record["multi_color_box_version"][0]
    record["multi_color_box_version"] = [
        {**version, "box_name": "ACE 2 Pro", "box_id": 0},
        {**version, "box_name": "ACE 2 Pro", "box_id": 1},
    ]
    record["max_box_num"] = 2
    record["multi_color_box"] = _unit(0, -1, FIRST_UNIT_COLOURS)
    return record


def _row(printer_id: int = cp.PRINTER_ID, first: int = -1, second: int = 1) -> dict:
    """The printer's E4 row: an array of both units, ``loaded_slot`` -1 and 1."""
    return {
        "id": printer_id,
        "name": "Kobra 4",
        "device_status": 1,
        "is_printing": 2,
        "max_box_num": 2,
        "multi_color_box": [
            _unit(0, first, FIRST_UNIT_COLOURS),
            _unit(1, second, SECOND_UNIT_COLOURS),
        ],
    }


async def _web_token_install(hass: HomeAssistant, cloud: FakeCloud) -> MockConfigEntry:
    """A clean install as a web-token client: no cloud MQTT at all."""
    cloud.printers[cp.PRINTER_ID] = _two_unit_record()
    cloud.rows = {cp.PRINTER_ID: _row()}
    return await setup_entry(hass, account_entry(mode=1))


def _slot_keys(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, str | None]:
    """unique id suffix -> device id, for the per-slot entities."""
    prefix = f"{payloads.MAC_UID}-"
    return {
        item.unique_id.removeprefix(prefix): item.device_id
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if item.unique_id.startswith(f"{prefix}ace_slot_")
    }


async def test_d37_clean_install_first_refresh_creates_the_second_unit(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """No cloud MQTT: the first refresh reads the E4 row and creates the
    second unit's device and D36's entities, exactly as for slots 1-4."""
    entry = await _web_token_install(hass, cloud)
    assert entry.state is ConfigEntryState.LOADED
    assert not cloud.links  # a web-token client has no cloud MQTT
    printer = entry.runtime_data.primary.printer
    assert [box.id for box in printer.state.ace_boxes] == [0, 1]
    second = find_device(hass, f"{cp.USER_ID}-{cp.PRINTER_ID}-ace1")
    assert second is not None
    first = find_device(hass, f"{cp.USER_ID}-{cp.PRINTER_ID}-ace0")
    assert first is not None
    assert second.model == "ACE 2 Pro"
    keys = _slot_keys(hass, entry)
    for number in range(5, 9):
        assert keys[f"ace_slot_{number}"] == second.id
    # Every slot 1-4 family has its slot 5-8 sibling, and nothing more.
    low = {k for k in keys if k.split("_")[2] in "1234"}
    high = {k for k in keys if k.split("_")[2] in "5678"}
    assert {k.replace(f"slot_{k.split('_')[2]}", "slot_N") for k in low} == {
        k.replace(f"slot_{k.split('_')[2]}", "slot_N") for k in high
    }
    assert all(keys[k] == second.id for k in high)
    assert all(keys[k] == first.id for k in low)
    state = hass.states.get("sensor.kobra_s1_cloud_ace_2_pro_2_ace_slot_6")
    assert state is not None
    assert state.state == HS
    assert state.attributes["color"] == [33, 39, 33]


async def test_d37_one_printer_list_request_per_poll_per_account(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Two printers that each give a second unit away: one E4 a poll."""
    cloud.printers[cp.PRINTER_ID] = _two_unit_record()
    cloud.printers[7] = _two_unit_record(7, name="Second")
    cloud.rows = {cp.PRINTER_ID: _row(), 7: _row(7)}
    entry = account_entry(mode=1)
    entry = await setup_entry(
        hass,
        account_entry(mode=1, data={**entry.data, "printer_ids": [cp.PRINTER_ID, 7]}),
    )
    assert cloud.list_reads == 1
    for coordinator in entry.runtime_data.coordinators.values():
        assert len(coordinator.printer.state.ace_boxes) == 2
    await _poll(hass, entry)
    assert cloud.list_reads == 2
    reads = cloud.printer_reads
    await _poll(hass, entry)
    assert cloud.list_reads == 3
    assert cloud.printer_reads == reads + 2  # one E6 each, one E4 for both


async def test_d37_no_printer_list_request_without_a_second_unit(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """One version entry and one unit known: the list is never read."""
    entry = await setup_entry(hass, account_entry(mode=1))
    await _poll(hass, entry)
    await _poll(hass, entry)
    assert cloud.list_reads == 0
    assert len(entry.runtime_data.primary.printer.state.ace_boxes) == 1


async def test_d37_more_than_one_unit_known_reads_the_list(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """A record with one version entry, but two units already known (from a
    report): the list is read too."""
    entry = await setup_entry(hass, account_entry(mode=1))
    printer = entry.runtime_data.primary.printer
    printer.state = dataclasses.replace(
        printer.state, ace_boxes=(*printer.state.ace_boxes, AceBox(id=1))
    )
    cloud.rows = {cp.PRINTER_ID: _row()}
    await _poll(hass, entry)
    assert cloud.list_reads == 1
    assert printer.ace_box(1) is not None
    assert printer.ace_box(1).loaded_slot_raw == 1


@pytest.mark.parametrize(
    "failure",
    [
        ServiceUnavailableError("down"),
        TimeoutError(),
        "no row",
        "row without units",
    ],
)
async def test_d37_the_list_can_only_add(
    hass: HomeAssistant, cloud: FakeCloud, failure: Any
) -> None:
    """E4 failing, timing out or without a readable row: the units stay as
    known, the poll succeeds and nothing goes unavailable."""
    entry = await _web_token_install(hass, cloud)
    coordinator = entry.runtime_data.primary
    before = coordinator.printer.state.ace_boxes
    assert len(before) == 2
    if isinstance(failure, Exception):
        cloud.list_error = failure
    elif failure == "no row":
        cloud.rows = {99: _row(99)}
    else:
        cloud.rows = {cp.PRINTER_ID: {"id": cp.PRINTER_ID, "multi_color_box": None}}
    cloud.printers[cp.PRINTER_ID]["multi_color_box"] = _unit(
        0, -1, FIRST_UNIT_COLOURS, temp=31
    )
    await _poll(hass, entry)
    assert coordinator.last_update_success
    boxes = coordinator.printer.state.ace_boxes
    assert [box.id for box in boxes] == [0, 1]
    assert boxes[0].temp == 31  # E6 still updates the unit it names
    assert boxes[1] == before[1]
    for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        state = hass.states.get(item.entity_id)
        if state is not None and "ace_slot_" in item.unique_id:
            assert state.state != STATE_UNAVAILABLE, item.entity_id


async def test_d37_failed_list_on_a_clean_install_fails_nothing(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The very first E4 fails: set-up still succeeds with the unit E6 names."""
    cloud.printers[cp.PRINTER_ID] = _two_unit_record()
    cloud.list_error = ServiceUnavailableError("down")
    entry = await setup_entry(hass, account_entry(mode=1))
    assert entry.state is ConfigEntryState.LOADED
    assert [b.id for b in entry.runtime_data.primary.printer.state.ace_boxes] == [0]
    cloud.list_error = None
    cloud.rows = {cp.PRINTER_ID: _row()}
    await _poll(hass, entry)
    assert find_device(hass, f"{cp.USER_ID}-{cp.PRINTER_ID}-ace1") is not None


def _cloud_printer() -> Printer:
    printer = make_printer()
    printer.source = "cloud"
    printer.cloud = CloudData()
    return printer


def test_d37_the_record_never_takes_a_unit_away() -> None:
    """E6 names unit 0 alone: unit 0 is updated by id, unit 1 kept."""
    printer = _cloud_printer()
    cloud_state.apply_detail(printer, PrinterDetail.from_data(_two_unit_record()))
    cloud_state.apply_printer_row(printer, PrinterSummary.from_data(_row()))
    assert [box.id for box in printer.state.ace_boxes] == [0, 1]
    record = _two_unit_record()
    record["multi_color_box"] = _unit(0, 2, FIRST_UNIT_COLOURS, temp=40)
    cloud_state.apply_detail(printer, PrinterDetail.from_data(record))
    first, second = printer.state.ace_boxes
    assert (first.id, first.temp, first.loaded_slot_raw) == (0, 40, 2)
    assert (second.id, second.loaded_slot_raw) == (1, 1)
    assert [unit.id for unit in printer.cloud.ace_units] == [0, 1]
    assert printer.cloud.ace_unit(0).temp == 40
    # A row naming the units again updates both, still in their places.
    cloud_state.apply_printer_row(printer, PrinterSummary.from_data(_row(second=3)))
    assert [box.loaded_slot_raw for box in printer.state.ace_boxes] == [-1, 3]


def test_d37_boxes_without_ids_are_replaced_whole() -> None:
    """Known boxes without an id cannot be matched: the record replaces them."""
    printer = _cloud_printer()
    printer.state = dataclasses.replace(
        printer.state, ace_boxes=(AceBox(id=None), AceBox(id=None))
    )
    cloud_state.apply_detail(printer, PrinterDetail.from_data(_two_unit_record()))
    assert [box.id for box in printer.state.ace_boxes] == [0]


def test_d37_d12_stands() -> None:
    """Once the printer reported a unit's loaded slot itself, the polled row
    does not put an older one back; without reports, the row's is used and
    names the feeding slot (slot 6, index 5)."""
    printer = _cloud_printer()
    cloud_state.apply_detail(printer, PrinterDetail.from_data(_two_unit_record()))
    cloud_state.apply_printer_row(printer, PrinterSummary.from_data(_row()))
    assert printer.ace_loaded_slots == (5,)
    assert printer.ace_feeding_slot == 5
    # A report from the printer: the second unit now feeds its slot 3.
    message = parse_cloud_message(
        cp.topic("multiColorBox"),
        cp.mqtt(
            "multiColorBox",
            "getInfo",
            "success",
            {
                "multi_color_box": [
                    _unit(0, -1, FIRST_UNIT_COLOURS),
                    _unit(1, 2, SECOND_UNIT_COLOURS),
                ]
            },
        ),
    )
    assert message is not None
    cloud_state.apply_message(printer, message)
    assert printer.ace_feeding_slot == 6
    cloud_state.apply_printer_row(printer, PrinterSummary.from_data(_row()))
    assert printer.ace_feeding_slot == 6  # the stale row is not put back
    assert printer.ace_box(1).loaded_slot_raw == 2


def test_d37_wants_the_list() -> None:
    printer = _cloud_printer()
    assert not cloud_state.wants_printer_list(printer)
    cloud_state.apply_detail(printer, PrinterDetail.from_data(cp.detail()))
    assert not cloud_state.wants_printer_list(printer)
    cloud_state.apply_detail(printer, PrinterDetail.from_data(_two_unit_record()))
    assert cloud_state.wants_printer_list(printer)
    lan = make_printer()  # no cloud record: only the known units count
    assert not cloud_state.wants_printer_list(lan)
    lan.state = dataclasses.replace(lan.state, ace_boxes=(AceBox(id=0), AceBox(id=1)))
    assert cloud_state.wants_printer_list(lan)


async def test_d37_web_token_print_from_the_second_unit_charged_to_slots_5_to_8(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """A clean web-token install, a single-material print fed from the second
    unit's slot 2: charged to slot 6 (store key "5")."""
    cloud.jobs = [cp.job(settings=json.dumps({"supplies_usage": 0}))]
    entry = await _web_token_install(hass, cloud)
    for usage in (1000, 4000):
        cloud.jobs[0]["settings"] = json.dumps({"supplies_usage": usage})
        await _poll(hass, entry)
    ledger = entry.runtime_data.ledger
    assert ledger.feeding_slot(cp.PRINTER_ID) == 5
    cloud.jobs[0]["print_status"] = 2
    await _poll(hass, entry)
    slots = ledger.data["printers"][str(cp.PRINTER_ID)]["slots"]
    used = {k: v["filament_used_g"] for k, v in slots.items() if v["filament_used_g"]}
    assert used == {"5": round(grams_from_length(4000, HS), 2)}


# == D38: a colour on exactly one reel, materials by family ===========================

# The report's reels, slots 1-8, every one PLA High Speed.
REELS = (
    [241, 240, 237],
    [225, 6, 0],
    [62, 85, 171],
    [61, 178, 78],
    [255, 115, 56],
    [33, 39, 33],
    [253, 219, 39],
    [248, 129, 146],
)
WHITE, CYAN, BLACK, GREEN = [255, 255, 255], [0, 156, 189], [33, 39, 33], [0, 128, 0]
JOB_LENGTH = 9075.0
FINISHED = {"state": "finished", "print_status": 2}


def _info(index: int, grams: float, color: Any, material: str | None = "PLA") -> Any:
    data: dict[str, Any] = {"paint_index": index, "filament_used": grams}
    if color is not None:
        data["paint_color"] = color
    if material is not None:
        data["material_type"] = material
    info = PaintInfo.from_data(data)
    assert info is not None
    return info


# The job: white 0.66 g, an unused colour, black 14.96 g, green 5.97 g, all PLA.
REPORT_JOB = (
    _info(0, 0.66, WHITE),
    _info(1, 0, CYAN),
    _info(2, 14.96, BLACK),
    _info(3, 5.97, GREEN),
)
TOTAL_G = 0.66 + 14.96 + 5.97
SHARE = {0: 0.66 / TOTAL_G, 2: 14.96 / TOTAL_G, 3: 5.97 / TOTAL_G}


class _PaintedPrinter(Printer):
    """A LAN-fed printer carrying a cloud job's per-material breakdown."""

    __slots__ = ("paints",)

    @property
    def job_paints(self) -> tuple[PaintInfo, ...]:
        return self.paints


def _painted(*paints: PaintInfo) -> _PaintedPrinter:
    base = make_printer()
    printer = _PaintedPrinter(identity=base.identity, info_seen=True)
    printer.paints = paints
    return printer


def _reel_box(box_id: int, loaded: int, empty: frozenset[int] = frozenset()) -> dict:
    return payloads.box(
        box_id,
        model_id=40002,
        loaded_slot=loaded,
        slots=[
            payloads.slot(
                index,
                type=HS,
                color=REELS[box_id * 4 + index],
                sku=f"HS{box_id}{index}",
                edit_status=2 if box_id * 4 + index in empty else 1,
            )
            for index in range(4)
        ],
    )


def _boxes(first: int, second: int, empty: frozenset[int] = frozenset()) -> dict:
    return payloads.ace(_reel_box(0, first, empty), _reel_box(1, second, empty))


def _job(usage: float, **changes: Any) -> dict[str, Any]:
    return payloads.info(
        project=payloads.job(task_id="-1", supplies_usage=usage, **changes)
    )


@pytest.fixture
async def ledger(hass: HomeAssistant) -> FilamentLedger:
    ledger = FilamentLedger(hass, "entry")
    await ledger.async_load()
    return ledger


def _run(ledger: FilamentLedger, printer: Printer, *steps: dict[str, Any]) -> None:
    for step in steps:
        feed(printer, step)
        ledger.update(printer)


def _used(ledger: FilamentLedger) -> dict[int, float]:
    slots = ledger.data["printers"].get(str(PID), {}).get("slots", {})
    return {
        int(index): slot["filament_used_g"]
        for index, slot in slots.items()
        if slot.get("filament_used_g")
    }


def _grams(length: float) -> float:
    return round(grams_from_length(length, HS), 2)


def _assert_used(ledger: FilamentLedger, expected: dict[int, float]) -> None:
    used = _used(ledger)
    assert used.keys() == expected.keys()
    for index, length in expected.items():
        assert used[index] == pytest.approx(_grams(length), abs=0.011), index
    # The shares never sum to more than the job.
    assert sum(used.values()) <= _grams(JOB_LENGTH) + 0.02


@pytest.mark.parametrize(
    ("name", "family"),
    [
        ("PLA", "pla"),
        ("PLA High Speed", "pla"),
        ("PLA+", "pla"),
        ("pla-cf", "pla"),
        ("PLA_Matte", "pla"),
        ("PLA/PHA", "pla"),
        ("PETG", "petg"),
        ("PET", "pet"),
        (" ;Pla ", "pla"),
        ("", ""),
        (None, ""),
    ],
)
def test_d38_material_family(name: str | None, family: str) -> None:
    assert material_family(name) == family


def test_d38_family_only_where_d29_compares() -> None:
    """Density, drying profile and abrasive handling still read the whole
    name: a family is not a material."""
    assert density("PETG High Speed") != density("PETG")
    assert drying_profile("PETG High Speed") != drying_profile("PETG")
    assert is_abrasive("pla-cf")
    assert not is_abrasive("PLA")


def _slots(*specs: tuple[list[int], str | None, int]) -> list:
    from anycubic_lan import AceSlot

    return [
        (index, AceSlot(index=index, material=m, color=tuple(c), edit_status=e))
        for index, (c, m, e) in enumerate(specs)
    ]


REPORT_SLOTS = _slots(*((reel, HS, 1) for reel in REELS))


def test_d38_families_match_in_the_exact_mapping() -> None:
    """``PLA`` against ``PLA High Speed`` is one family; ``PETG`` and ``PET``
    are two; a missing name still matches."""
    paints = [_info(0, 5, BLACK, "PLA"), _info(1, 5, REELS[3], "pla+")]
    assert paint_slot_map(paints, REPORT_SLOTS) == {0: 5, 1: 3}
    pet = _slots((BLACK, "PET", 1), (GREEN, None, 1))
    assert paint_slot_map([_info(0, 5, BLACK, "PETG")], pet) is None
    assert paint_slot_map([_info(0, 5, GREEN, "PETG")], pet) == {0: 1}
    assert paint_slot_pins([_info(0, 5, BLACK, "PETG")], pet) == {}


def test_d38_pins() -> None:
    """Black sits on exactly one reel: pinned. White and green sit on none;
    an unused colour is no material of the job."""
    assert paint_slot_pins(REPORT_JOB, REPORT_SLOTS) == {2: 5}
    assert paint_slot_map(REPORT_JOB, REPORT_SLOTS) is None
    # A colour on two reels is not certain; an empty reel is no candidate.
    twice = _slots((BLACK, HS, 1), (BLACK, HS, 1), (GREEN, HS, 2))
    assert paint_slot_pins([_info(0, 5, BLACK), _info(1, 5, GREEN)], twice) == {}
    # No colour: not pinned.
    assert paint_slot_pins([_info(0, 5, None), _info(1, 5, BLACK)], REPORT_SLOTS) == {
        1: 5
    }


def test_d38_two_materials_pinned_to_one_slot_pin_neither() -> None:
    paints = [_info(0, 5, BLACK, "PLA"), _info(1, 5, BLACK, None), _info(2, 5, GREEN)]
    assert paint_slot_pins(paints, REPORT_SLOTS) == {}


async def test_d38_case_1_feed_beside_the_pinned_slot(ledger: FilamentLedger) -> None:
    """Fed 300 mm from slot 3 and 2700 mm from slot 4: slot 6 gets black's
    share, slots 3 and 4 10 % and 90 % of the rest."""
    printer = _painted(*REPORT_JOB)
    _run(
        ledger,
        printer,
        _boxes(2, -1),
        _job(0),
        _job(300),
        _boxes(3, -1),
        _job(3000),
        _boxes(3, 0),  # both units report a slot: the rest is fed by no known slot
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    rest = SHARE[0] + SHARE[3]
    _assert_used(
        ledger,
        {
            5: JOB_LENGTH * SHARE[2],
            2: JOB_LENGTH * rest * 0.1,
            3: JOB_LENGTH * rest * 0.9,
        },
    )
    assert sum(_used(ledger).values()) == pytest.approx(_grams(JOB_LENGTH), abs=0.02)


async def test_d38_case_2_feed_on_every_slot_wins(ledger: FilamentLedger) -> None:
    """Fed from slots 3, 4 and 6 (1000, 3000, 6000 mm): split 10/30/60 by
    feed, as D36 says. Measured beats estimated."""
    printer = _painted(*REPORT_JOB)
    _run(
        ledger,
        printer,
        _boxes(2, -1),
        _job(0),
        _job(907.5),
        _boxes(3, -1),
        _job(3630),
        _boxes(-1, 1),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    _assert_used(
        ledger,
        {2: JOB_LENGTH * 0.1, 3: JOB_LENGTH * 0.3, 5: JOB_LENGTH * 0.6},
    )


async def test_d38_case_3_feed_on_one_other_slot(ledger: FilamentLedger) -> None:
    """Fed from slot 4 only: slot 6 gets black's share, slot 4 the rest."""
    printer = _painted(*REPORT_JOB)
    _run(
        ledger,
        printer,
        _boxes(3, -1),
        _job(0),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    _assert_used(
        ledger,
        {5: JOB_LENGTH * SHARE[2], 3: JOB_LENGTH * (SHARE[0] + SHARE[3])},
    )


async def test_d38_case_4_never_seen_feeding(ledger: FilamentLedger) -> None:
    """No feed seen: slot 6 black's share, white to slot 1 and green to
    slot 4 (their ``paint_index``, both with reels)."""
    printer = _painted(*REPORT_JOB)
    _run(
        ledger,
        printer,
        _boxes(-1, -1),
        _job(0),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    _assert_used(
        ledger,
        {
            5: JOB_LENGTH * SHARE[2],
            0: JOB_LENGTH * SHARE[0],
            3: JOB_LENGTH * SHARE[3],
        },
    )
    assert sum(_used(ledger).values()) == pytest.approx(_grams(JOB_LENGTH), abs=0.02)


async def test_d38_case_4_without_a_reel_in_slot_1(ledger: FilamentLedger) -> None:
    """The same with slot 1 empty: the white is charged nowhere."""
    printer = _painted(*REPORT_JOB)
    empty = frozenset({0})
    _run(
        ledger,
        printer,
        _boxes(-1, -1, empty),
        _job(0),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    _assert_used(ledger, {5: JOB_LENGTH * SHARE[2], 3: JOB_LENGTH * SHARE[3]})
    assert sum(_used(ledger).values()) < _grams(JOB_LENGTH)


async def test_d38_feed_only_on_the_pinned_slot(ledger: FilamentLedger) -> None:
    """Seen feeding 5000 mm from slot 6 only, the pinned slot: slot 6 gets
    black's share and no more; white and green go to slots 1 and 4 by
    ``paint_index``. The rest is never shared with a pinned slot (B8-A1)."""
    printer = _painted(*REPORT_JOB)
    _run(
        ledger,
        printer,
        _boxes(-1, 1),
        _job(0),
        _job(5000),
        _boxes(-1, -1),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    assert ledger._running == {}
    _assert_used(
        ledger,
        {
            5: JOB_LENGTH * SHARE[2],
            0: JOB_LENGTH * SHARE[0],
            3: JOB_LENGTH * SHARE[3],
        },
    )


async def test_d38_rest_to_the_unpinned_slot_alone(ledger: FilamentLedger) -> None:
    """Green pinned to slot 4, never seen feeding; feed seen on slot 6
    (black's) and slot 3 (unpinned): the rest, white, goes to slot 3 alone,
    and slot 6 gets only black's share (B8-A1)."""
    green_on_reel = _info(3, 5.97, REELS[3])
    printer = _painted(REPORT_JOB[0], REPORT_JOB[1], REPORT_JOB[2], green_on_reel)
    _run(
        ledger,
        printer,
        _boxes(2, -1),
        _job(0),
        _job(1000),
        _boxes(-1, 1),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    assert printer.job_slot_map is None  # the white sits on no reel
    _assert_used(
        ledger,
        {
            5: JOB_LENGTH * SHARE[2],
            3: JOB_LENGTH * SHARE[3],
            2: JOB_LENGTH * SHARE[0],
        },
    )


async def test_d38_paint_index_taken_by_a_pinned_material(
    ledger: FilamentLedger,
) -> None:
    """A remaining material whose ``paint_index`` is a pinned slot goes to no
    slot: black (index 0) sits on slot 6, the white's index is 5."""
    printer = _painted(_info(0, 10, BLACK), _info(5, 10, WHITE))
    _run(
        ledger,
        printer,
        _boxes(-1, -1),
        _job(0),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    _assert_used(ledger, {5: JOB_LENGTH * 0.5})


async def test_d38_two_pinned_to_one_slot_fall_back_to_paint_index(
    ledger: FilamentLedger,
) -> None:
    """Nothing pinned: as today, each colour index taken as the slot."""
    printer = _painted(_info(0, 10, BLACK, "PLA"), _info(1, 10, BLACK, None))
    _run(
        ledger,
        printer,
        _boxes(-1, -1),
        _job(0),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    assert printer.job_slot_pins == {}
    _assert_used(ledger, {0: JOB_LENGTH * 0.5, 1: JOB_LENGTH * 0.5})


async def test_d38_exact_mapping_still_wins(ledger: FilamentLedger) -> None:
    """Every colour on a reel of its family: each goes to its reel, whatever
    the slots were seen feeding."""
    printer = _painted(_info(0, 15, BLACK), _info(1, 5, REELS[3]))
    _run(
        ledger,
        printer,
        _boxes(0, -1),
        _job(0),
        _job(3000),
        _boxes(-1, 3),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    assert printer.job_slot_map == {0: 5, 1: 3}
    _assert_used(ledger, {5: JOB_LENGTH * 0.75, 3: JOB_LENGTH * 0.25})


async def test_d38_single_material_job_unchanged(ledger: FilamentLedger) -> None:
    """One material: the slot that fed it, whatever its colour."""
    printer = _painted(_info(0, 15, BLACK))
    _run(
        ledger,
        printer,
        _boxes(2, -1),
        _job(0),
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    assert printer.job_slot_pins == {}
    _assert_used(ledger, {2: JOB_LENGTH})


async def test_d38_pins_survive_the_other_source_merge(
    ledger: FilamentLedger,
) -> None:
    """A run without a breakdown takes the other source's, pins included."""
    from custom_components.anycubic_cloud.ledger import _RunningJob

    lan = _RunningJob(42, "job", 100.0)
    cloud = _RunningJob(42, "job", 50.0, shares={0: 0.5, 1: 0.5}, pins={0: 5})
    ledger._running[(PID, "cloud")] = cloud
    ledger._merge_other_source(PID, lan)
    assert lan.pins == {0: 5}
    assert lan.shares == {0: 0.5, 1: 0.5}


async def test_d38_a_changed_breakdown_drops_the_old_pins(
    ledger: FilamentLedger,
) -> None:
    """Pins found for one breakdown are dropped when the breakdown changes."""
    printer = _painted(_info(0, 10, BLACK), _info(1, 10, WHITE))
    _run(ledger, printer, _boxes(-1, -1), _job(0))
    running = ledger._running[(PID, "lan")]
    assert running.pins == {0: 5}
    printer.paints = (_info(0, 10, WHITE), _info(1, 10, CYAN), _info(2, 10, WHITE))
    _run(ledger, printer, _job(10))
    assert running.pins == {}


async def test_d38_a_revised_breakdown_under_the_same_indexes_drops_old_pins(
    ledger: FilamentLedger,
) -> None:
    """Black at index 0 replaced by a colour no reel holds: its old slot 6 pin
    is not kept, and the job is charged by ``paint_index`` instead."""
    printer = _painted(_info(0, 10, BLACK), _info(1, 10, CYAN))
    _run(ledger, printer, _boxes(-1, -1), _job(0))
    running = ledger._running[(PID, "lan")]
    assert running.pins == {0: 5}
    printer.paints = (_info(0, 10, WHITE), _info(1, 10, CYAN))
    _run(
        ledger,
        printer,
        _job(JOB_LENGTH),
        _job(JOB_LENGTH, **FINISHED),
    )
    assert 5 not in _used(ledger)
    _assert_used(ledger, {0: JOB_LENGTH * 0.5, 1: JOB_LENGTH * 0.5})


# == D39: elapsed time follows the printer ============================================

TOP_LEVEL = 3358


def _record(task: int = cp.JOB_ID, settings_time: int | None = None, **kw: Any) -> Any:
    settings: dict[str, Any] = {"curr_layer": 3, "state": "printing"}
    if settings_time is not None:
        settings["print_time"] = settings_time
    return cp.job(id=task, print_time=TOP_LEVEL, settings=json.dumps(settings), **kw)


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


def test_d39_the_reported_series() -> None:
    """``3 -> 3358 -> 4 -> 3358 -> 5 ...``: the printer's counter over MQTT
    and the job list's top-level figure at each refresh. 3.0 reads
    3, 4, 5, ..., 369 and stays at 369 after the job."""
    printer = _cloud_printer()
    _poll_job(printer, _record(settings_time=2))
    seen = []
    for minute in range(3, 370):
        _push(printer, minute)
        seen.append(printer.job_elapsed_minutes)
        # The refresh: half without settings.print_time, half with it lagging.
        lag = None if minute % 2 else minute - 1
        _poll_job(printer, _record(settings_time=lag))
        seen.append(printer.job_elapsed_minutes)
    series = [m for i, m in enumerate(seen) if i == 0 or m != seen[i - 1]]
    assert series == list(range(3, 370))
    for record in (
        _record(settings_time=369, print_status=2),
        _record(print_status=2),
        _record(settings_time=368, print_status=2),
    ):
        _poll_job(printer, record)
        assert printer.job_elapsed_minutes == 369


def test_d39_restart_mid_job_then_a_poll_before_any_report() -> None:
    """A fresh start mid-job: the record's settings figure, then the
    printer's counter, and the top-level figure never again."""
    printer = _cloud_printer()
    _poll_job(printer, _record(settings_time=120))
    assert printer.job_elapsed_minutes == 120
    _poll_job(printer, _record())
    assert printer.job_elapsed_minutes == 120
    _push(printer, 121)
    _poll_job(printer, _record())
    assert printer.job_elapsed_minutes == 121
    _poll_job(printer, _record(settings_time=125))
    assert printer.job_elapsed_minutes == 125
    _push(printer, 124)  # never back
    assert printer.job_elapsed_minutes == 125


def test_d39_restart_mid_job_without_settings_figure() -> None:
    """A record without ``settings.print_time`` reads the top-level figure,
    as today, until the printer reports its own counter."""
    printer = _cloud_printer()
    _poll_job(printer, _record())
    assert printer.job_elapsed_minutes == TOP_LEVEL
    _push(printer, 121)
    assert printer.job_elapsed_minutes == 121
    _poll_job(printer, _record())
    assert printer.job_elapsed_minutes == 121


def test_d39_a_new_task_id_starts_from_its_own_figure() -> None:
    printer = _cloud_printer()
    _poll_job(printer, _record(settings_time=2))
    _push(printer, 369)
    _poll_job(printer, _record(settings_time=369, print_status=2))
    assert printer.job_elapsed_minutes == 369
    _poll_job(printer, _record(task=cp.JOB_ID + 1, settings_time=1))
    assert printer.job_elapsed_minutes == 1
    _poll_job(printer, _record(task=cp.JOB_ID + 2))
    assert printer.job_elapsed_minutes == TOP_LEVEL
    record = _record(task=cp.JOB_ID + 3)
    record["print_time"] = 5
    _poll_job(printer, record)
    assert printer.job_elapsed_minutes == 5


def test_d39_a_job_never_seen_over_mqtt() -> None:
    """A web-token client: ``settings.print_time`` where the record has it,
    else the top-level figure; within the job it never goes back."""
    printer = _cloud_printer()
    _poll_job(printer, _record(settings_time=10))
    assert printer.job_elapsed_minutes == 10
    _poll_job(printer, _record(settings_time=12))
    assert printer.job_elapsed_minutes == 12
    _poll_job(printer, _record(settings_time=11))
    assert printer.job_elapsed_minutes == 12
    _poll_job(printer, _record())
    assert printer.job_elapsed_minutes == 12  # never the top-level figure
    other = _cloud_printer()
    _poll_job(other, cp.job(print_time=40))
    assert other.job_elapsed_minutes == 40
    _poll_job(other, cp.job(print_time=41))
    assert other.job_elapsed_minutes == 41
    _poll_job(other, cp.job(print_time=39))
    assert other.job_elapsed_minutes == 41
    _poll_job(other, cp.job(print_time=None))
    assert other.job_elapsed_minutes == 41
    _poll_job(other, cp.job(settings=json.dumps({"print_time": 30})))
    assert other.job_elapsed_minutes == 30  # the printer's figure replaces it


def test_d39_remaining_time_and_lifetime_untouched() -> None:
    printer = _cloud_printer()
    _poll_job(printer, _record(settings_time=5, remain_time=42))
    assert printer.job_remaining_minutes == 42
    _push(printer, 6)
    _poll_job(printer, _record(remain_time=41))
    assert printer.job_remaining_minutes == 41


async def test_d39_through_home_assistant(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The sensor itself: the printer's counter, the refresh's top-level
    figure ignored, the last figure kept after the job."""
    cloud.jobs = [_record(settings_time=2)]
    cloud.printers[cp.PRINTER_ID]["is_printing"] = 2  # busy: no start refresh
    entry = await setup_entry(
        hass,
        account_entry(options={**account_entry().options, "mqtt_connect_mode": 4}),
    )
    sensor = "sensor.kobra_s1_cloud_job_time_elapsed"
    assert hass.states.get(sensor).state == "2"
    for minute in (3, 4, 5):
        cloud.feed(
            cp.mqtt(
                "print",
                "start",
                "printing",
                {"taskid": cp.JOB_ID, "print_time": minute},
            )
        )
        await _settle(hass)
        assert hass.states.get(sensor).state == str(minute)
        cloud.jobs = [_record()]
        await _poll(hass, entry)
        assert hass.states.get(sensor).state == str(minute)
    cloud.jobs = [_record(settings_time=369, print_status=2)]
    await _poll(hass, entry)
    assert hass.states.get(sensor).state == "369"
    cloud.jobs = [_record(print_status=2)]
    await _poll(hass, entry)
    assert hass.states.get(sensor).state == "369"


# == D40: no deprecated device-registry call ==========================================

DHCP = DhcpServiceInfo(ip="192.0.2.99", hostname="kobra-s1", macaddress="a4e88d8054c8")


def _deprecation_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if (
            record.name == "homeassistant.helpers.frame"
            and "anycubic_cloud" in record.getMessage()
        )
        or "custom integration 'anycubic_cloud'" in record.getMessage()
    ]


async def test_d40_no_deprecated_use_reported(
    hass: HomeAssistant,
    cloud: FakeCloud,
    printer: MockPrinter,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """On the installed Home Assistant, nothing from the frame helper names
    this integration after: set-up of a cloud and a LAN entry, entity
    creation for a printer with an ACE, deselecting a printer, and a DHCP
    discovery of a printer already set up. Both ACE devices stay linked to
    their printer's device."""
    caplog.set_level(logging.WARNING)
    # A cloud entry with two printers, one with two ACE units.
    record = _two_unit_record()
    record["base"]["machine_mac"] = "a4:e8:8d:00:00:01"  # not the LAN printer
    cloud.printers[cp.PRINTER_ID] = record
    cloud.rows = {cp.PRINTER_ID: _row()}
    cloud.printers[7] = cp.detail(7, name="Second")
    base = account_entry(mode=1)
    cloud_entry = await setup_entry(
        hass,
        account_entry(mode=1, data={**base.data, "printer_ids": [cp.PRINTER_ID, 7]}),
    )
    assert cloud_entry.state is ConfigEntryState.LOADED
    parent = find_device(hass, f"{cp.USER_ID}-{cp.PRINTER_ID}")
    assert parent is not None
    for box in (0, 1):
        ace = find_device(hass, f"{cp.USER_ID}-{cp.PRINTER_ID}-ace{box}")
        assert ace is not None
        assert ace.via_device_id == parent.id
    assert find_device(hass, f"{cp.USER_ID}-7") is not None
    # A LAN entry whose printer has an ACE.
    printer.connect_payloads[1] = payloads.ace(payloads.box(0), payloads.box(1))
    lan = await setup_entry(hass, lan_entry())
    assert lan.state is ConfigEntryState.LOADED
    lan_parent = find_device(hass, f"None-{payloads.PRINTER_ID}")
    assert lan_parent is not None
    for box in (0, 1):
        ace = find_device(hass, f"None-{payloads.PRINTER_ID}-ace{box}")
        assert ace is not None
        assert ace.via_device_id == lan_parent.id
    # Deselecting printer 7: its device leaves the entry on the reload.
    hass.config_entries.async_update_entry(
        cloud_entry, data={**cloud_entry.data, "printer_ids": [cp.PRINTER_ID]}
    )
    assert await hass.config_entries.async_reload(cloud_entry.entry_id)
    await _settle(hass)
    assert find_device(hass, f"{cp.USER_ID}-7") is None
    # A DHCP discovery of the printer already set up.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_DHCP}, data=DHCP
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    await _settle(hass)
    assert _deprecation_lines(caplog) == []
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


class _OldDeviceInfo(TypedDict, total=False):
    """The device info of Home Assistant before 2026.9: no parent id."""

    identifiers: set[tuple[str, str]]
    name: str
    via_device: tuple[str, str]


class _NewDeviceInfo(TypedDict, total=False):
    """2026.9 to 2026.11: the parent's registry id."""

    identifiers: set[tuple[str, str]]
    via_device_id: str


class _ReportedKeys:
    def __get__(self, instance: object, owner: type) -> frozenset[str]:
        raise AssertionError("read a deprecated TypedDict key attribute")


class _MappingAccess:
    """Mapping use of a dataclass device info is reported from 2026.12."""

    def keys(self) -> Any:
        raise AssertionError("unpacked a device info")

    def update(self, other: Any) -> Any:
        raise AssertionError("updated a device info as a mapping")

    def __getitem__(self, key: str) -> Any:
        raise AssertionError("read a device info as a mapping")


@dataclasses.dataclass(slots=True, kw_only=True)
class _DataclassDeviceInfo(_MappingAccess):
    """2026.12's shape: a dataclass whose TypedDict attributes are reported."""

    __optional_keys__ = _ReportedKeys()
    __required_keys__ = _ReportedKeys()
    identifiers: set[tuple[str, str]] | None = None
    manufacturer: str | None = None
    model: str | None = None
    name: str | None = None
    sw_version: str | None = None
    serial_number: str | None = None
    connections: set[tuple[str, str]] | None = None
    via_device_id: str | None = None
    via_device: tuple[str, str] | None = None


def test_d40_device_info_fields_of_every_shape() -> None:
    """Each registry shape is read the way it allows (D40)."""
    assert "via_device_id" not in device_info_fields(_OldDeviceInfo)
    assert "via_device_id" in device_info_fields(_NewDeviceInfo)
    assert "via_device_id" in device_info_fields(_DataclassDeviceInfo)


async def test_d40_device_info_built_whole_in_the_other_shape(
    hass: HomeAssistant, cloud: FakeCloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dataclass device info is never read or changed as a mapping, and a
    device is registered from plain fields, not by unpacking a device info.
    The ACE's device info names its printer by registry id, or, before
    2026.9, by identifier."""
    entry = await setup_entry(hass, account_entry())
    coordinator = entry.runtime_data.primary
    monkeypatch.setattr(entity_module, "_DEVICE_INFO", _DataclassDeviceInfo)
    monkeypatch.setattr(entity_module, "VIA_DEVICE_ID", True)
    info = device_info(coordinator, Device.ACE1)
    assert isinstance(info, _DataclassDeviceInfo)
    assert info.via_device_id == coordinator.printer_device_id
    assert info.via_device is None
    printer_info = device_info(coordinator, Device.PRINTER)
    assert isinstance(printer_info, _DataclassDeviceInfo)
    assert printer_info.connections is not None
    monkeypatch.setattr(entity_module, "VIA_DEVICE_ID", False)
    old = device_fields(coordinator, Device.ACE1)
    assert old["via_device"] == (DOMAIN, f"{cp.USER_ID}-{cp.PRINTER_ID}")
    assert "via_device_id" not in old
    monkeypatch.setattr(entity_module, "VIA_DEVICE_ID", True)
    coordinator.printer_device_id = None
    assert "via_device_id" not in device_fields(coordinator, Device.ACE1)
    # Registering the printer passes plain keyword arguments.
    calls: list[dict[str, Any]] = []

    class _Registry:
        def async_get_or_create(self, **kwargs: Any) -> Any:
            calls.append(kwargs)
            return type("Device", (), {"id": "printer-device"})()

    with patch.object(entity_module.dr, "async_get", return_value=_Registry()):
        entity_module.async_register_printer_device(coordinator)
    assert type(calls[0]) is dict
    assert calls[0]["identifiers"] == {(DOMAIN, f"{cp.USER_ID}-{cp.PRINTER_ID}")}
    assert coordinator.printer_device_id == "printer-device"


class _ReportedEntries:
    def __get__(self, instance: object, owner: type) -> set[str]:
        raise AssertionError("read DeviceEntry.config_entries")


class _SingleEntryDevice:
    """From 2026.9 a device belongs to one entry; the set is reported."""

    config_entries = _ReportedEntries()

    def __init__(self, entry_id: str) -> None:
        self.config_entry_id = entry_id


class _SharedEntryDevice:
    """Before 2026.9 a device may belong to several entries."""

    def __init__(self, *entry_ids: str) -> None:
        self.config_entries = set(entry_ids)


def test_d40_the_owner_of_a_device_in_every_shape() -> None:
    assert owned_by_entry_alone(_SingleEntryDevice("a"), "a")  # type: ignore[arg-type]
    assert not owned_by_entry_alone(_SingleEntryDevice("b"), "a")  # type: ignore[arg-type]
    assert owned_by_entry_alone(_SharedEntryDevice("a"), "a")  # type: ignore[arg-type]
    assert not owned_by_entry_alone(_SharedEntryDevice("a", "b"), "a")  # type: ignore[arg-type]


def test_d40_the_installed_shape() -> None:
    """Whichever shape is installed, the module read it without reporting."""
    fields = device_info_fields()
    assert "identifiers" in fields
    assert ("via_device_id" in fields) == entity_module.VIA_DEVICE_ID


async def test_d40_deselected_printer_device_removed(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The device of a printer no longer selected, and its ACE, are removed
    on set-up on the installed Home Assistant."""
    entry = account_entry()
    entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    for identifier in (f"{cp.USER_ID}-999", f"{cp.USER_ID}-999-ace0"):
        registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(DOMAIN, identifier)}
        )
    await hass.config_entries.async_setup(entry.entry_id)
    await _settle(hass)
    assert find_device(hass, f"{cp.USER_ID}-999") is None
    assert find_device(hass, f"{cp.USER_ID}-999-ace0") is None
    assert find_device(hass, ace_identifier(entry, cp.PRINTER_ID, 0)[1]) is not None
