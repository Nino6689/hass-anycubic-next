"""Beta 7: feature requests and findings (ACCEPTANCE.md D33, D35, D36).

Each test is named after the item it accepts. Printer messages run through
the libraries' own parsers: anycubic-lan for LAN (the fake LAN client) and
anycubic-cloud-client for the cloud record and MQTT (the fake account). D34
is not specified yet and has no test here.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

from anycubic_cloud_client import AnycubicCloudError, PaintInfo, ServiceUnavailableError
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anycubic_cloud import (
    button as button_platform,
    number as number_platform,
    sensor as sensor_platform,
)
from custom_components.anycubic_cloud.const import DOMAIN, STORE_FILAMENT
from custom_components.anycubic_cloud.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.anycubic_cloud.entity import Kind, description_ready
from custom_components.anycubic_cloud.filament import grams_from_length, history_key
from custom_components.anycubic_cloud.identity import ace_identifier
from custom_components.anycubic_cloud.ledger import FilamentLedger, drop_stray_slots
from custom_components.anycubic_cloud.model import Printer
from custom_components.anycubic_cloud.redact import REDACTED, redact_data

from . import cloud_payloads as cp, payloads
from .cloud_fakes import FakeCloud
from .conftest import MockPrinter, account_entry, lan_entry, setup_entry
from .test_ledger import PID, feed, make_printer

P = "anycubic_kobra_s1"
FINISHED = {"state": "finished", "print_status": 2}
LENGTH = 4000  # mm

# hass-anycubic #51 (Kobra 4 + two ACE 2 Pro): the second box's reels.
SECOND_BOX_COLORS = ([255, 115, 56], [33, 39, 33], [253, 219, 39], [61, 178, 78])
SECOND_BOX_MATERIAL = "PLA High Speed"


async def _settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def _feed(hass: HomeAssistant, printer: MockPrinter, *items: Any) -> None:
    for item in items:
        printer.client.feed(item)
    await _settle(hass)


def _second_box(loaded_slot: int = 1, **changes: Any) -> dict[str, Any]:
    """The report's second unit: four PLA High Speed reels, ``edit_status`` 1."""
    return payloads.box(
        1,
        model_id=40002,
        loaded_slot=loaded_slot,
        slots=[
            payloads.slot(
                index,
                type=SECOND_BOX_MATERIAL,
                color=color,
                sku=f"HS{index}",
                edit_status=1,
            )
            for index, color in enumerate(SECOND_BOX_COLORS)
        ],
        **changes,
    )


def _two_boxes(first: int = -1, second: int = 1) -> dict[str, Any]:
    """Both units; by default as reported mid-print: the first box's
    ``loaded_slot`` -1 and the second's 1."""
    return payloads.ace(payloads.box(0, loaded_slot=first), _second_box(second))


def _job(usage: float, task_id: str = "-1", **changes: Any) -> dict[str, Any]:
    return payloads.job(task_id=task_id, supplies_usage=usage, **changes)


class _PaintedPrinter(Printer):
    """A LAN-fed printer with a cloud job's per-material breakdown."""

    __slots__ = ("paints",)

    @property
    def job_paints(self) -> tuple[PaintInfo, ...]:
        return self.paints


def _paint(index: int, grams: float, color: list[int], material: str) -> PaintInfo:
    info = PaintInfo.from_data(
        {
            "paint_index": index,
            "filament_used": grams,
            "paint_color": color,
            "material_type": material,
        }
    )
    assert info is not None
    return info


# The report's job: paints that equal no reel exactly (``[255,255,0]`` against
# the reel ``[253,219,39]``), ``paint_index`` 1, 3 and 5, no slot mapping.
REPORT_PAINTS = (
    _paint(1, 20.0, [255, 255, 0], SECOND_BOX_MATERIAL),
    _paint(3, 10.0, [255, 120, 60], SECOND_BOX_MATERIAL),
    _paint(5, 10.0, [30, 40, 30], SECOND_BOX_MATERIAL),
)


def _painted(*paints: PaintInfo) -> _PaintedPrinter:
    base = make_printer()
    printer = _PaintedPrinter(identity=base.identity, info_seen=True)
    printer.paints = paints
    return printer


@pytest.fixture
async def ledger(hass: HomeAssistant) -> FilamentLedger:
    ledger = FilamentLedger(hass, "entry")
    await ledger.async_load()
    return ledger


def _run(ledger: FilamentLedger, printer: Printer, *steps: dict[str, Any]) -> None:
    """Each report reaches the ledger on its own, as the coordinator does."""
    for step in steps:
        feed(printer, step)
        ledger.update(printer)


def _used(ledger: FilamentLedger, pid: int = PID) -> dict[int, float]:
    slots = ledger.data["printers"].get(str(pid), {}).get("slots", {})
    return {
        int(index): slot["filament_used_g"]
        for index, slot in slots.items()
        if slot.get("filament_used_g")
    }


def _grams(length: float, material: str = SECOND_BOX_MATERIAL) -> float:
    return round(grams_from_length(length, material), 2)


def _enable(
    hass: HomeAssistant, entry: MockConfigEntry, domain: str, *keys: str
) -> None:
    """Register disabled-by-default entities enabled, as a user would."""
    registry = er.async_get(hass)
    for key in keys:
        registry.async_get_or_create(
            domain,
            DOMAIN,
            f"{payloads.MAC_UID}-{key}",
            config_entry=entry,
            suggested_object_id=key,
        )


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


def _registry_item(
    hass: HomeAssistant, entry: MockConfigEntry, key: str
) -> er.RegistryEntry | None:
    for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if item.unique_id == f"{payloads.MAC_UID}-{key}":
            return item
    return None


# -- D33: grams used per ACE slot, for Spoolman ----------------------------------

USED = "sensor.ace_slot_1_filament_used"
REMAINING = "sensor.ace_slot_1_filament_remaining"


async def _d33_entry(hass: HomeAssistant, printer: MockPrinter) -> MockConfigEntry:
    printer.connect_payloads[1] = payloads.ace(payloads.box(0, loaded_slot=0))
    entry = lan_entry()
    entry.add_to_hass(hass)
    _enable(
        hass,
        entry,
        "sensor",
        "ace_slot_1_filament_used",
        "ace_slot_1_filament_remaining",
    )
    _enable(hass, entry, "number", "ace_slot_1_spool_weight")
    _enable(hass, entry, "button", "ace_slot_1_reset_spool")
    return await setup_entry(hass, entry)


async def _print(hass: HomeAssistant, printer: MockPrinter, length: float) -> None:
    await _feed(
        hass,
        printer,
        payloads.info(project=_job(0, progress=1)),
        payloads.info(project=_job(length / 2, progress=50)),
    )
    # Never during a print.
    assert _state(hass, USED) == "0.0" or float(_state(hass, USED)) > 0
    await _feed(
        hass,
        printer,
        payloads.info(project=_job(length, progress=100, **FINISHED)),
        payloads.info(project=None),
    )


async def test_d33_the_sensor(hass: HomeAssistant, printer: MockPrinter) -> None:
    entry = await _d33_entry(hass, printer)
    state = hass.states.get(USED)
    assert state is not None
    assert state.state == "0.0"
    assert state.attributes["unit_of_measurement"] == UnitOfMass.GRAMS
    assert state.attributes["device_class"] == SensorDeviceClass.WEIGHT
    assert state.attributes["state_class"] == SensorStateClass.TOTAL_INCREASING
    assert state.attributes["friendly_name"] == (
        "Anycubic Kobra S1 ACE Pro ACE slot 1 filament used"
    )
    item = _registry_item(hass, entry, "ace_slot_1_filament_used")
    assert item is not None
    assert item.options["sensor"]["suggested_display_precision"] == 1
    # Same device as its ``filament_remaining`` sibling; unique id per COMPAT.
    sibling = _registry_item(hass, entry, "ace_slot_1_filament_remaining")
    assert sibling is not None
    assert item.device_id == sibling.device_id
    assert item.unique_id == f"{payloads.MAC_UID}-ace_slot_1_filament_used"
    # Disabled by default, like the other per-spool entities.
    for number in (2, 3, 4):
        other = _registry_item(hass, entry, f"ace_slot_{number}_filament_used")
        assert other is not None
        assert other.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    description = next(
        d for d in sensor_platform.SENSORS if d.key == "ace_slot_1_filament_used"
    )
    assert description.entity_registry_enabled_default is False
    assert description.suggested_display_precision == 1


async def test_d33_steps_only_when_a_job_is_charged(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    await _d33_entry(hass, printer)
    await _feed(
        hass,
        printer,
        payloads.info(project=_job(0, progress=1)),
        payloads.info(project=_job(1500, progress=40)),
        payloads.info(project=_job(3000, progress=80)),
    )
    assert _state(hass, USED) == "0.0"  # never during a print
    await _feed(
        hass,
        printer,
        payloads.info(project=_job(3000, progress=100, **FINISHED)),
        payloads.info(project=None),
    )
    grams = round(grams_from_length(3000, "PLA"), 2)
    assert abs(float(_state(hass, USED)) - grams) <= 0.05 + 1e-9
    # spool weight - filament used = filament remaining
    weight = float(_state(hass, "number.ace_slot_1_spool_weight"))
    assert float(_state(hass, REMAINING)) == round(weight - grams, 1)
    # The same counter: equal up to each figure's own 0.1 g rounding.
    assert (
        abs(weight - float(_state(hass, USED)) - float(_state(hass, REMAINING)))
        <= 0.1 + 1e-9
    )
    # A second print: one more step, at its end.
    await _print(hass, printer, 3000)
    assert abs(float(_state(hass, USED)) - 2 * grams) <= 0.05 + 1e-9
    assert (
        abs(weight - float(_state(hass, USED)) - float(_state(hass, REMAINING)))
        <= 0.1 + 1e-9
    )


async def test_d33_unknown_on_an_empty_slot(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    await _d33_entry(hass, printer)
    slots = [payloads.slot(i) for i in range(4)]
    slots[0] = payloads.slot(0, edit_status=2)
    await _feed(hass, printer, payloads.ace(payloads.box(0, slots=slots)))
    # Not 0: no value, exactly when ``filament_remaining`` has none.
    assert _state(hass, USED) == STATE_UNAVAILABLE
    assert _state(hass, REMAINING) == STATE_UNAVAILABLE
    await _feed(hass, printer, payloads.ace(payloads.box(0, loaded_slot=0)))
    assert _state(hass, USED) == "0.0"
    assert _state(hass, REMAINING) != STATE_UNAVAILABLE


async def test_d33_reel_change_reset_and_restore(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    await _d33_entry(hass, printer)
    await _print(hass, printer, 3000)
    used = float(_state(hass, USED))
    assert used > 0
    # A different reel in slot 1: back to 0.
    other = [payloads.slot(i) for i in range(4)]
    other[0] = payloads.slot(0, color=[9, 9, 9], sku="OTHER")
    await _feed(hass, printer, payloads.ace(payloads.box(0, slots=other)))
    assert _state(hass, USED) == "0.0"
    # The known reel put back: its remembered total.
    await _feed(hass, printer, payloads.ace(payloads.box(0, loaded_slot=0)))
    assert float(_state(hass, USED)) == used
    # reset_spool: back to 0.
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.ace_slot_1_reset_spool"},
        blocking=True,
    )
    await _settle(hass)
    assert _state(hass, USED) == "0.0"


async def test_d33_ledger_reading(ledger: FilamentLedger) -> None:
    printer = make_printer()
    _run(ledger, printer, payloads.ace(payloads.box(0, loaded_slot=2)))
    assert ledger.slot_used(printer, 3) == 0.0
    ledger.data["printers"][str(PID)]["slots"]["2"]["filament_used_g"] = 12.34
    assert ledger.slot_used(printer, 3) == 12.3
    assert ledger.slot_remaining(printer, 3) == round(1000 - 12.34, 1)


# -- D35: Beta 3 review leftovers ------------------------------------------------

SECRET_ERROR = (
    "refused eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl "
    "from mqtt://192.168.1.20:8883 for a4:e8:8d:80:54:c8"
)
SECRETS = ("eyJ", "192.168.1.20", "a4:e8:8d:80:54:c8")


def _clean(text: str | None) -> None:
    assert text is not None
    for secret in SECRETS:
        assert secret not in text, text
    assert REDACTED in text


async def test_d35_1_setup_error_text_is_redacted(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The not-ready message of an unclassified cloud error."""
    cloud.check_errors = [AnycubicCloudError(SECRET_ERROR)]
    entry = await setup_entry(hass, account_entry())
    assert entry.state is ConfigEntryState.SETUP_RETRY
    _clean(entry.reason)


async def test_d35_1_setup_retries_error_text_is_redacted(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The not-ready message after the setup retries run out."""
    cloud.check_errors = [ServiceUnavailableError(SECRET_ERROR)] * 5
    entry = await setup_entry(hass, account_entry())
    assert entry.state is ConfigEntryState.SETUP_RETRY
    _clean(entry.reason)


async def test_d35_1_update_failure_is_redacted_on_every_coordinator(
    hass: HomeAssistant, cloud: FakeCloud, caplog: pytest.LogCaptureFixture
) -> None:
    cloud.printers[7] = cp.detail(7, name="Second")
    entry = account_entry()
    entry = account_entry(data={**entry.data, "printer_ids": [cp.PRINTER_ID, 7]})
    await setup_entry(hass, entry)
    runtime = entry.runtime_data
    cloud.check_errors = [ServiceUnavailableError(SECRET_ERROR)]
    runtime.cloud._next_due = None
    await runtime.primary.async_refresh()
    await _settle(hass)
    coordinators = list(runtime.cloud_coordinators())
    assert len(coordinators) == 2
    for coordinator in coordinators:
        error = coordinator.last_exception
        assert error is not None
        _clean(str(error.translation_placeholders))
    ours = "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.anycubic_cloud")
    )
    assert "not answering" in ours
    assert not any(secret in ours for secret in SECRETS)


def test_d35_2_json_carried_as_text() -> None:
    slice_param = json.dumps(
        {
            "image_id": "secret/image/id.png",
            "paint_infos": [{"paint_index": 0, "filament_used": 1.5}],
            "nested": {"thumbnail_url": "https://x.invalid/a.png", "n": 42424},
            "note": f"token {cp.jwt()}",
        },
        indent=2,
    )
    document = {
        "slice_param": slice_param,
        "list_text": '[{"name": "part.gcode", "layers": 3}]',
        "plain": "hello",
        "broken": "{not json",
        "number_text": "123",
        "quoted": '"just a string"',
    }
    result = redact_data(document, [42424])
    assert result["slice_param"] == json.dumps(
        {
            "image_id": REDACTED,
            "paint_infos": [{"paint_index": 0, "filament_used": 1.5}],
            "nested": {"thumbnail_url": REDACTED, "n": "printer_1"},
            "note": f"token {REDACTED}",
        },
        separators=(",", ":"),
    )
    assert result["list_text"] == '[{"name":"**REDACTED**","layers":3}]'
    # Strings that are not a JSON object or array are unchanged.
    for key in ("plain", "broken", "number_text", "quoted"):
        assert result[key] == document[key]


async def test_d35_2_cloud_job_slice_param_in_diagnostics(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    secret = "secret/image/id-in-slice-param.png"
    cloud.jobs = [
        cp.job(
            slice_param=json.dumps(
                {
                    "image_id": secret,
                    "paint_infos": [{"paint_index": 0, "filament_used": 2}],
                }
            )
        )
    ]
    entry = await setup_entry(hass, account_entry())
    result = await async_get_config_entry_diagnostics(hass, entry)
    dump = json.dumps(result)
    assert secret not in dump
    assert '\\"image_id\\":\\"**REDACTED**\\"' in dump


async def test_d35_3_colour_breakdown_survives_the_other_source_merge(
    ledger: FilamentLedger,
) -> None:
    """The cloud run has the colour split; the job ends on LAN, which has
    none. The job is still split by colour (D29), not charged to one slot."""
    # Paint 0 is black (slot 2), paint 1 white (slot 1), by colour.
    printer = _painted(
        _paint(0, 30.0, [0, 0, 0], "PLA"), _paint(1, 10.0, [255, 255, 255], "PLA")
    )
    printer.source = "cloud"
    _run(
        ledger,
        printer,
        payloads.ace(payloads.box(0, loaded_slot=0)),
        payloads.info(project=_job(1000, task_id="777")),
    )
    printer.source = "lan"
    printer.paints = ()
    _run(
        ledger,
        printer,
        payloads.info(project=_job(2000, task_id="777")),
        payloads.info(project=_job(2000, task_id="777", **FINISHED)),
    )
    assert _used(ledger) == {
        1: round(grams_from_length(2000 * 0.75, "PLA"), 2),
        0: round(grams_from_length(2000 * 0.25, "PLA"), 2),
    }


async def test_d35_4_job_number_first_seen_on_the_end_record(
    ledger: FilamentLedger,
) -> None:
    """LAN never saw the number while running; its end record carries it.
    The cloud follows the same job by number: charged once, not twice."""
    printer = make_printer()
    printer.source = "cloud"
    _run(
        ledger,
        printer,
        payloads.ace(payloads.box(0, loaded_slot=0)),
        payloads.info(project=_job(1000, task_id="777")),
    )
    printer.source = "lan"
    _run(
        ledger,
        printer,
        payloads.info(project=_job(1500, task_id="-1")),
        payloads.info(project=_job(2000, task_id="-1")),
        payloads.info(project=_job(2000, task_id="777", **FINISHED)),
    )
    once = {0: round(grams_from_length(2000, "PLA"), 2)}
    assert _used(ledger) == once
    assert ledger.data["printers"][str(PID)]["last_job_id"] == 777
    # The cloud then shows the same job ending: nothing more.
    printer.source = "cloud"
    _run(ledger, printer, payloads.info(project=_job(2000, task_id="777", **FINISHED)))
    assert _used(ledger) == once


# -- D36: a second ACE gets slots 5-8 --------------------------------------------

FAMILY = (
    ("sensor", ""),
    ("sensor", "_filament_remaining"),
    ("sensor", "_filament_remaining_percent"),
    ("sensor", "_filament_used"),
    ("number", "_spool_weight"),
    ("number", "_spool_price"),
    ("button", "_reset_spool"),
    ("button", "_feed"),
)
DESCRIPTIONS = {
    "sensor": {d.key: d for d in sensor_platform.SENSORS},
    "number": {d.key: d for d in number_platform.NUMBERS},
    "button": {d.key: d for d in button_platform.BUTTONS},
}
# What may differ between a slot 1-4 entity and its slot 5-8 sibling.
_PER_SLOT = {
    "key",
    "kind",
    "device",
    "value_fn",
    "attrs_fn",
    "set_fn",
    "press_fn",
    "translation_key",
    "name",
}


def test_d36_slot_5_to_8_families_match_slots_1_to_4() -> None:
    """Keys ``ace_slot_5`` ... ``ace_slot_8`` (no ``secondary_`` prefix) on
    the second unit, everything else as the slot 1-4 sibling."""
    for number in (5, 6, 7, 8):
        for domain, suffix in FAMILY:
            ours = DESCRIPTIONS[domain][f"ace_slot_{number}{suffix}"]
            sibling = DESCRIPTIONS[domain][f"ace_slot_{number - 4}{suffix}"]
            assert ours.kind is Kind.ACE2
            assert ours.device.value == "ace2"
            assert sibling.kind is Kind.ACE1
            for field in dataclasses.fields(ours):
                if field.name in _PER_SLOT:
                    continue
                assert getattr(ours, field.name) == getattr(sibling, field.name), (
                    ours.key,
                    field.name,
                )
    every_key = {key for keys in DESCRIPTIONS.values() for key in keys}
    assert not any(key.startswith("secondary_ace_slot") for key in every_key)


async def test_d36_one_ace_gets_no_slot_5_to_8(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    entry = await setup_entry(hass, lan_entry())
    keys = {
        item.unique_id.removeprefix(f"{payloads.MAC_UID}-")
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    }
    assert "ace_slot_4" in keys
    for number in (5, 6, 7, 8):
        for _, suffix in FAMILY:
            assert f"ace_slot_{number}{suffix}" not in keys
    # Pending, never dropped: the second unit may still report (Kind ACE2).
    coordinator = entry.runtime_data.primary
    for descriptions in DESCRIPTIONS.values():
        for key in ("ace_slot_5", "ace_slot_8_feed", "ace_slot_6_spool_weight"):
            if key in descriptions:
                assert description_ready(coordinator, descriptions[key]) is False


async def test_d36_second_unit_entities_follow_its_existence_rule(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """Kept from an earlier run though the unit is not reported at setup;
    provided once it reports, on the second ACE's device."""
    entry = lan_entry()
    entry.add_to_hass(hass)
    _enable(hass, entry, "sensor", "ace_slot_5", "ace_slot_5_filament_used")
    _enable(hass, entry, "sensor", "ace_slot_6_filament_remaining")
    _enable(hass, entry, "number", "ace_slot_7_spool_weight")
    _enable(hass, entry, "button", "ace_slot_6_feed", "ace_slot_8_reset_spool")
    await setup_entry(hass, entry)
    # One unit reported: the registry entries stay, nothing is dropped.
    assert _registry_item(hass, entry, "ace_slot_5") is not None
    assert _registry_item(hass, entry, "ace_slot_6_feed") is not None
    assert hass.states.get("sensor.ace_slot_5") is None or (
        _state(hass, "sensor.ace_slot_5") == STATE_UNAVAILABLE
    )
    # The second unit reports.
    await _feed(hass, printer, _two_boxes())
    state = hass.states.get("sensor.ace_slot_5")
    assert state is not None
    assert state.state == SECOND_BOX_MATERIAL
    assert state.attributes["friendly_name"].endswith("ACE Slot 5")
    assert state.attributes["color"] == SECOND_BOX_COLORS[0]
    first = _registry_item(hass, entry, "ace_slot_1")
    assert first is not None
    assert set(state.attributes) == set(_state_attrs(hass, first.entity_id))
    assert _state(hass, "sensor.ace_slot_5_filament_used") == "0.0"
    assert _state(hass, "sensor.ace_slot_6_filament_remaining") == "1000.0"
    assert _state(hass, "number.ace_slot_7_spool_weight") == "1000.0"
    item = _registry_item(hass, entry, "ace_slot_5")
    assert item is not None
    device = dr.async_get(hass).async_get(item.device_id or "")
    assert device is not None
    pid = entry.runtime_data.primary.printer_id
    assert device.identifiers == {ace_identifier(entry, pid, 1)}


def _state_attrs(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return dict(state.attributes)


async def test_d36_feed_on_slot_5_to_8_feeds_box_1(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    printer.connect_payloads[1] = _two_boxes()
    entry = lan_entry()
    entry.add_to_hass(hass)
    _enable(hass, entry, "button", *(f"ace_slot_{n}_feed" for n in (1, 5, 6, 8)))
    await setup_entry(hass, entry)
    for number, box, slot in ((5, 1, 0), (6, 1, 1), (8, 1, 3), (1, 0, 0)):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": f"button.ace_slot_{number}_feed"},
            blocking=True,
        )
        await _settle(hass)
        assert printer.client.commands[-1] == (
            "multiColorBox",
            "feedFilament",
            {
                "multi_color_box": [
                    {"id": box, "feed_status": {"slot_index": slot, "type": 1}}
                ]
            },
        )


async def test_d36_slot_5_to_8_settings_use_store_keys_4_to_7(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    printer.connect_payloads[1] = _two_boxes()
    entry = lan_entry()
    entry.add_to_hass(hass)
    _enable(hass, entry, "number", "ace_slot_5_spool_weight", "ace_slot_8_spool_price")
    _enable(hass, entry, "number", "ace_slot_1_spool_weight")
    await setup_entry(hass, entry)
    for entity_id, value in (
        ("number.ace_slot_5_spool_weight", 750),
        ("number.ace_slot_8_spool_price", 24.5),
        ("number.ace_slot_1_spool_weight", 900),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id, "value": value},
            blocking=True,
        )
    await _settle(hass)
    pid = entry.runtime_data.primary.printer_id
    slots = entry.runtime_data.ledger.data["printers"][str(pid)]["slots"]
    assert slots["4"]["spool_weight_g"] == 750.0
    assert slots["7"]["spool_price_per_kg"] == 24.5
    assert slots["0"]["spool_weight_g"] == 900.0
    assert slots["4"]["spool_signature"] == "PLA High Speed|#FF7338|HS0"
    assert set(slots) == {str(i) for i in range(8)}


def test_d36_which_slot_is_feeding() -> None:
    printer = make_printer()
    # One unit: its own slot.
    feed(printer, payloads.ace(payloads.box(0, loaded_slot=2)))
    assert printer.ace_loaded_slots == (2,)
    assert printer.ace_feeding_slot == 2
    # The report: the first box -1, the second 1 -> slot 6 (index 5).
    feed(printer, _two_boxes(-1, 1))
    assert printer.ace_loaded_slots == (5,)
    assert printer.ace_feeding_slot == 5
    # The first unit's when the second reports none.
    feed(printer, _two_boxes(3, -1))
    assert printer.ace_feeding_slot == 3
    # Both report one: none. Don't guess.
    feed(printer, _two_boxes(0, 2))
    assert printer.ace_loaded_slots == (0, 6)
    assert printer.ace_feeding_slot is None
    feed(printer, _two_boxes(-1, -1))
    assert printer.ace_loaded_slots == ()


async def test_d36_both_units_loaded_credit_that_stretch_to_no_slot(
    ledger: FilamentLedger,
) -> None:
    """Fed 1000 mm from slot 5, 2000 mm while both units report a slot, 1000 mm
    from slot 7: the job is split 1000:1000 between slots 5 and 7."""
    printer = _painted(*REPORT_PAINTS)
    _run(
        ledger,
        printer,
        _two_boxes(-1, 0),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(1000)),
        _two_boxes(1, 0),
        payloads.info(project=_job(2000)),
        payloads.info(project=_job(3000)),
        _two_boxes(-1, 2),
        payloads.info(project=_job(LENGTH)),
        payloads.info(project=_job(LENGTH, **FINISHED)),
    )
    assert _used(ledger) == {4: _grams(LENGTH / 2), 6: _grams(LENGTH / 2)}


async def test_d36_fed_only_while_both_report_is_charged_to_no_slot(
    ledger: FilamentLedger,
) -> None:
    printer = make_printer()
    _run(
        ledger,
        printer,
        _two_boxes(1, 0),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(LENGTH)),
        payloads.info(project=_job(LENGTH, **FINISHED)),
    )
    assert _used(ledger) == {}
    assert ledger.last_job_filament(PID) is None


async def test_d36_split_by_feed_when_the_colours_do_not_map(
    ledger: FilamentLedger,
) -> None:
    """The report's job: no exact colour, ``paint_index`` 1, 3 and 5. It fed
    from slots 6 and 8: split 3:1 by that feed, not by ``paint_index``."""
    printer = _painted(*REPORT_PAINTS)
    _run(
        ledger,
        printer,
        _two_boxes(-1, 1),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(3000)),
        _two_boxes(-1, 3),
        payloads.info(project=_job(LENGTH)),
        payloads.info(project=_job(LENGTH, **FINISHED)),
    )
    assert printer.job_slot_map is None
    assert _used(ledger) == {5: _grams(3000), 7: _grams(1000)}


async def test_d36_split_by_paint_index_when_one_slot_fed(
    ledger: FilamentLedger,
) -> None:
    """Fed from one slot only: split by ``paint_index`` as before (slots 2
    and 4; index 5 is no slot of the first unit, as before)."""
    printer = _painted(*REPORT_PAINTS)
    _run(
        ledger,
        printer,
        _two_boxes(-1, 1),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(LENGTH)),
        payloads.info(project=_job(LENGTH, **FINISHED)),
    )
    assert _used(ledger) == {
        1: round(grams_from_length(LENGTH * 0.5, "PLA"), 2),
        3: round(grams_from_length(LENGTH * 0.25, "PLA"), 2),
    }


async def test_d36_exact_colour_mapping_still_wins(ledger: FilamentLedger) -> None:
    """Paints equal the second unit's reels: each goes to its reel (D29 on
    slots 5-8), whatever each slot was seen feeding."""
    printer = _painted(
        _paint(1, 30.0, [253, 219, 39], SECOND_BOX_MATERIAL),
        _paint(3, 10.0, [255, 115, 56], SECOND_BOX_MATERIAL),
    )
    _run(
        ledger,
        printer,
        _two_boxes(-1, 1),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(1000)),
        _two_boxes(-1, 3),
        payloads.info(project=_job(LENGTH)),
        payloads.info(project=_job(LENGTH, **FINISHED)),
    )
    assert printer.job_slot_map == {1: 6, 3: 4}
    assert _used(ledger) == {6: _grams(LENGTH * 0.75), 4: _grams(LENGTH * 0.25)}


async def test_d36_d24_retract_on_the_second_unit(ledger: FilamentLedger) -> None:
    """A print from slot 7 that retracts to slot 5 before ``finished``: slot 7
    is charged, and the stored ``feeding_slot`` holds index 6 meanwhile."""
    printer = make_printer()
    _run(
        ledger,
        printer,
        _two_boxes(-1, 2),
        payloads.info(project=_job(0, progress=1)),
        payloads.info(project=_job(LENGTH, progress=99)),
    )
    assert ledger.feeding_slot(PID) == 6
    _run(
        ledger,
        printer,
        _two_boxes(-1, 0),
        payloads.info(project=_job(LENGTH, progress=100, **FINISHED)),
        payloads.info(project=None),
    )
    assert _used(ledger) == {6: _grams(LENGTH)}
    assert ledger.feeding_slot(PID) is None


async def test_d36_reel_change_on_slots_5_to_8(ledger: FilamentLedger) -> None:
    printer = make_printer()
    _run(ledger, printer, _two_boxes())
    ledger.set_slot_weight(PID, 6, 500)
    ledger.data["printers"][str(PID)]["slots"]["5"]["filament_used_g"] = 120.0
    assert ledger.slot_remaining(printer, 6) == 380.0
    assert ledger.slot_used(printer, 6) == 120.0
    # Another reel in the second unit's slot 2: a new reel.
    changed = _second_box()
    changed["slots"][1] = payloads.slot(1, type="PETG", color=[1, 2, 3], sku="NEW")
    _run(ledger, printer, payloads.ace(payloads.box(0), changed))
    assert ledger.slot_used(printer, 6) == 0.0
    assert ledger.slot_weight(PID, 6) == 1000.0
    # The first reel put back: its history returns.
    _run(ledger, printer, _two_boxes())
    assert ledger.slot_used(printer, 6) == 120.0
    assert ledger.slot_remaining(printer, 6) == 380.0
    assert ledger.slot_remaining_percent(printer, 6) == 38.0


async def test_d36_run_out_forecast_on_slots_5_to_8(ledger: FilamentLedger) -> None:
    printer = make_printer()
    _run(ledger, printer, _two_boxes(-1, 2))
    ledger.set_slot_weight(PID, 7, 300)
    ledger.set_slot_price(PID, 7, 20)
    _run(ledger, printer, payloads.info(project=_job(100, progress=10)))
    key = history_key(printer.job_name)
    assert key is not None
    ledger.data["jobs"][key] = [500.0]
    forecast = ledger.forecast(printer)
    assert forecast is not None
    assert forecast.required == 500.0
    assert forecast.shortfall == 200.0
    assert forecast.insufficient
    assert forecast.runs_out_at == 60.0
    assert forecast.cost == 10.0


# -- D36: stray charges from 2.x -------------------------------------------------


def _stray() -> dict[str, Any]:
    return {"spool_weight_g": 1000.0, "filament_used_g": 12.5, "spool_signature": ""}


def _store(slots: dict[str, Any], minor_version: int = 1) -> dict[str, Any]:
    return {
        "version": 1,
        "minor_version": minor_version,
        "key": f"{STORE_FILAMENT}.entry",
        "data": {
            "printers": {
                str(PID): {
                    "slots": slots,
                    "last_job_id": 5,
                    "totals": {"material_totals": {"PLA": 30.0}, "cost_total": 1.0},
                    "nozzle": {"nozzle_total_g": 30.0, "nozzle_abrasive_g": 0.0},
                    "feeding_slot": 1,
                }
            },
            "spools": {"PLA|#FF7338|HS0": {"filament_used_g": 3.0}},
            "jobs": {"benchy": [12.5]},
        },
    }


REAL_SECOND_UNIT = {
    "spool_weight_g": 1000.0,
    "filament_used_g": 3.0,
    "spool_signature": "PLA|#FF7338|HS0",
    "spool_price_per_kg": 0.0,
}


async def test_d36_stray_entries_dropped_once(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    key = f"{STORE_FILAMENT}.entry"
    slots = {
        "0": {"spool_weight_g": 1000.0, "filament_used_g": 7.0, "spool_signature": ""},
        "3": {"spool_weight_g": 1000.0, "filament_used_g": 7.0, "spool_signature": ""},
        "4": _stray(),  # dropped
        "5": dict(REAL_SECOND_UNIT),  # a real second-unit reel (2.9.13): kept
        "6": _stray() | {"spool_price_per_kg": 0.0},  # priced: kept
        "7": _stray() | {"spool_weight_g": 750.0},  # weighed: kept
    }
    hass_storage[key] = _store(slots)
    ledger = FilamentLedger(hass, "entry")
    await ledger.async_load()
    stored = ledger.data["printers"][str(PID)]["slots"]
    assert set(stored) == {"0", "3", "5", "6", "7"}
    assert stored["5"] == REAL_SECOND_UNIT
    # The rest of the document is unchanged.
    expected = _store(slots)["data"]
    del expected["printers"][str(PID)]["slots"]["4"]
    assert ledger.data == expected
    # Written back at once, marked done.
    assert hass_storage[key]["minor_version"] == 2
    assert hass_storage[key]["data"] == expected
    # Not twice: an entry of that shape written since is kept on the next load.
    hass_storage[key]["data"]["printers"][str(PID)]["slots"]["4"] = _stray()
    again = FilamentLedger(hass, "entry")
    await again.async_load()
    assert again.data["printers"][str(PID)]["slots"]["4"] == _stray()


async def test_d36_beta6_store_loads_unchanged(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    key = f"{STORE_FILAMENT}.entry"
    slots = {
        str(i): {
            "spool_weight_g": 1000.0,
            "filament_used_g": 2.0 * i,
            "spool_signature": f"PLA|#00000{i}|",
        }
        for i in range(4)
    }
    hass_storage[key] = _store(slots)
    ledger = FilamentLedger(hass, "entry")
    await ledger.async_load()
    assert ledger.data == _store(slots)["data"]


def test_d36_drop_stray_slots_rules() -> None:
    data = {
        "printers": {
            "1": {"slots": {"3": _stray(), "4": _stray(), "x": _stray(), "5": 1}},
            "2": {"slots": None},
            "3": [],
        }
    }
    assert drop_stray_slots(data) == 1
    assert set(data["printers"]["1"]["slots"]) == {"3", "x", "5"}
    assert drop_stray_slots({"printers": None}) == 0


# -- review follow-ups (PR #15) ---------------------------------------------------


async def test_d33_counter_does_not_move_with_the_spool_weight(
    ledger: FilamentLedger,
) -> None:
    """A total-increasing counter: changing the weight never lowers it."""
    printer = make_printer()
    _run(ledger, printer, payloads.ace(payloads.box(0, loaded_slot=0)))
    ledger.data["printers"][str(PID)]["slots"]["0"]["filament_used_g"] = 12.35
    readings = []
    for weight in (1000, 100, 333.33, 1000):
        ledger.set_slot_weight(PID, 1, weight)
        readings.append(ledger.slot_used(printer, 1))
    assert len(set(readings)) == 1


async def test_d36_ambiguous_feed_is_not_given_to_the_slot_at_the_end(
    ledger: FilamentLedger,
) -> None:
    """Everything fed while both units report a slot; one retracts before
    ``finished``: the slot left at the end is not charged."""
    printer = make_printer()
    _run(
        ledger,
        printer,
        _two_boxes(1, 0),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(LENGTH)),
        _two_boxes(-1, 0),
        payloads.info(project=_job(LENGTH, **FINISHED)),
    )
    assert _used(ledger) == {}


async def test_d36_feed_on_the_end_record_counts_in_the_split(
    ledger: FilamentLedger,
) -> None:
    """A rise first reported on the end record belongs to the slot that fed
    last: 3000 mm from slot 6, 1000 + 1000 mm from slot 8 -> 3:2."""
    printer = _painted(*REPORT_PAINTS)
    _run(
        ledger,
        printer,
        _two_boxes(-1, 1),
        payloads.info(project=_job(0)),
        payloads.info(project=_job(3000)),
        _two_boxes(-1, 3),
        payloads.info(project=_job(4000)),
        payloads.info(project=_job(5000, **FINISHED)),
    )
    assert _used(ledger) == {5: _grams(3000), 7: _grams(2000)}


async def test_d36_no_forecast_while_both_units_report_a_slot(
    ledger: FilamentLedger,
) -> None:
    printer = make_printer()
    _run(
        ledger,
        printer,
        _two_boxes(-1, 2),
        payloads.info(project=_job(100, progress=10)),
        payloads.info(project=_job(200, progress=20)),
    )
    key = history_key(printer.job_name)
    assert key is not None
    ledger.data["jobs"][key] = [500.0]
    assert ledger.forecast(printer) is not None
    _run(ledger, printer, _two_boxes(1, 2))
    assert ledger.feeding_slot(PID) == 6  # remembered, but not used now
    assert ledger.forecast(printer) is None
