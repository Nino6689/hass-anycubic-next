"""Beta 15: a report from 3.0.0-beta.14 (ACCEPTANCE.md D48).

A box is the place it has in the printer's box list, whatever its id. The
#64 box (a Kobra X with one box whose id is -1) is built from the spec's
values; printer records and pushed reports run through anycubic-cloud-client's
parsers, LAN reports through anycubic-lan's.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from anycubic_cloud_client import PrinterDetail, PrinterSummary, parse_cloud_message
from anycubic_lan import FeedSource, FilamentFeed
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anycubic_cloud import cloud_state
from custom_components.anycubic_cloud.const import DOMAIN
from custom_components.anycubic_cloud.filament import rgb_to_hex, spool_signature
from custom_components.anycubic_cloud.model import (
    Printer,
    PrinterIdentity,
    place_of_id,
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

PID = cp.PRINTER_ID
KOBRA_X = 20030
NAME = "Kobra X"
X = "kobra_x"
"""The printer's entity id prefix."""
ACE = f"{X}_feeder"
"""The #64 box's entity id prefix on a new install: from its device's name,
``<printer> Feeder`` (B15-Q1)."""
PLA_PLUS = "PLA+"
COLOURS = ([255, 255, 255], [20, 20, 20], [200, 30, 30], [30, 60, 200])
"""The four reels' colours (made up; the report gives none)."""


# == the #64 box ======================================================================


def _slots(**changes: Any) -> list[dict[str, Any]]:
    return [
        {
            "index": index,
            "sku": f"PP{index}",
            "type": PLA_PLUS,
            "color": [*colour, 255],
            "color_group": [[*colour, 255]],
            "status": 5,
            "edit_status": 0,
            "icon_type": 0,
            "consumables_percent": 0,
        }
        | changes
        for index, colour in enumerate(COLOURS)
    ]


def box_64(box_id: int = -1, **changes: Any) -> dict[str, Any]:
    """hass-anycubic #64's box: model 40002, status 1, ``loaded_slot`` 3 and
    four PLA+ reels, each slot in status 5."""
    return (
        cp.ace_box(box_id, model_id=40002, status=1, loaded_slot=3, slots=_slots())
        | changes
    )


def kobra_x_64(box_id: int = -1, **changes: Any) -> dict[str, Any]:
    """The printer record of #64: a Kobra X printing, its one box."""
    return (
        cp.detail(
            name=NAME,
            model="Anycubic Kobra X",
            machine_type=KOBRA_X,
            is_printing=2,
            multi_color_box=[box_64(box_id)],
            multi_color_box_version=[
                {
                    "box_name": "ACE 2 Pro",
                    "need_update": 0,
                    "firmware_version": "1.0.8",
                    "target_version": "1.0.8",
                    "box_id": box_id,
                }
            ],
        )
        | changes
    )


async def _settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def _cloud(hass: HomeAssistant) -> MockConfigEntry:
    """An account entry whose cloud MQTT is up."""
    entry = account_entry()
    return await setup_entry(
        hass, account_entry(options={**entry.options, "mqtt_connect_mode": 4})
    )


async def _poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.runtime_data.cloud._next_due = None
    await entry.runtime_data.primary.async_refresh()
    await _settle(hass)


def _entity(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    """The entity id of ``key`` on the entry's printer (by unique id)."""
    for item in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if item.unique_id.endswith(f"-{key}"):
            return item.entity_id
    raise AssertionError(key)


def _enable(hass: HomeAssistant, entity_id: str) -> None:
    er.async_get(hass).async_update_entity(entity_id, disabled_by=None)


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


def _attrs(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return dict(state.attributes)


def _printer(entry: MockConfigEntry) -> Printer:
    printer: Printer = entry.runtime_data.primary.printer
    return printer


# == D48: the #64 printer, through Home Assistant =====================================


async def test_d48_the_64_box_is_the_first_ace(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """``ace_spools`` active with four reels and ``box_id`` -1, slot 4
    loaded, the four slots PLA+ in their colours."""
    cloud.printers[PID] = kobra_x_64()
    entry = await _cloud(hass)
    spools = _entity(hass, entry, "ace_spools")
    assert spools == f"sensor.{ACE}_ace_spools"
    assert _state(hass, spools) == "active"
    attributes = _attrs(hass, spools)
    assert [slot["slot"] for slot in attributes["spool_info"]] == [1, 2, 3, 4]
    assert attributes["box_info"]["box_id"] == -1
    assert attributes["box_info"]["model_id"] == 40002
    assert attributes["box_info"]["loaded_slot"] == 4
    assert _state(hass, _entity(hass, entry, "ace_loaded_slot")) == "4"
    for number, colour in enumerate(COLOURS, start=1):
        slot = _entity(hass, entry, f"ace_slot_{number}")
        assert _state(hass, slot) == PLA_PLUS
        assert _attrs(hass, slot)["color_hex"] == rgb_to_hex(colour)
    # The cloud's record of each slot is the box's (D48).
    assert [slot["color_group"] for slot in attributes["spool_info"]] == [
        [[*colour, 255]] for colour in COLOURS
    ]
    # Drying and firmware are the first box's too.
    assert _state(hass, _entity(hass, entry, "dry_status_is_drying")) == "off"
    firmware = _entity(hass, entry, "multi_color_box_fw_version")
    assert _attrs(hass, firmware)["installed_version"] == "1.0.8"


async def test_d48_the_64_device_is_the_feeder(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Its device is ``<printer> Feeder``, model ``Built-in feeder``, with the
    same identifier; a new install's entity ids follow that name, as 2.x's
    and a two-box Kobra X's do (B15-Q1)."""
    cloud.printers[PID] = kobra_x_64()
    entry = await _cloud(hass)
    device = find_device(hass, f"{cp.USER_ID}-{PID}-ace0")
    assert device is not None
    assert device.name == f"{NAME} Feeder"
    assert device.model == "Built-in feeder"
    assert find_device(hass, f"{cp.USER_ID}-{PID}-ace1") is None
    # Entity ids of a new install: from "<printer> Feeder".
    assert _entity(hass, entry, "ace_loaded_slot") == f"sensor.{ACE}_ace_loaded_slot"
    assert _entity(hass, entry, "ace_slot_4") == f"sensor.{ACE}_ace_slot_4"
    assert _attrs(hass, f"sensor.{ACE}_ace_spools")["friendly_name"] == (
        f"{NAME} Feeder ACE Spools"
    )
    assert hass.states.get(f"sensor.{X}_ace_2_pro_ace_spools") is None
    # The printer's own entities are untouched.
    assert _entity(hass, entry, "job_filament_required") == (
        f"sensor.{X}_job_filament_required"
    )


async def test_d48_a_registered_entity_id_is_kept(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """An upgraded install keeps the entity id it has: here the one a new
    install of beta 14 was given, from ``<printer> <model>``."""
    cloud.printers[PID] = kobra_x_64()
    entry = account_entry(options={**account_entry().options, "mqtt_connect_mode": 4})
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{payloads.MAC_UID}-ace_spools",
        config_entry=entry,
        suggested_object_id=f"{X}_ace_2_pro_ace_spools",
    )
    await setup_entry(hass, entry)
    assert _entity(hass, entry, "ace_spools") == f"sensor.{X}_ace_2_pro_ace_spools"
    assert _state(hass, f"sensor.{X}_ace_2_pro_ace_spools") == "active"
    assert _attrs(hass, f"sensor.{X}_ace_2_pro_ace_spools")["friendly_name"] == (
        f"{NAME} Feeder ACE Spools"
    )
    # Its other entities, new to the registry, follow the device's name.
    assert _entity(hass, entry, "ace_loaded_slot") == f"sensor.{ACE}_ace_loaded_slot"


async def test_d48_the_64_forecast_and_charge(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """While the job runs the forecast is for slot 4; at the end the job is
    charged to slot 4 and its reel; the slot's remaining grams come from the
    ledger."""
    cloud.printers[PID] = kobra_x_64()
    cloud.jobs = [cp.job(progress=60, settings='{"supplies_usage": 20000}')]
    entry = await _cloud(hass)
    remaining = _entity(hass, entry, "ace_slot_4_filament_remaining")
    _enable(hass, remaining)
    await hass.config_entries.async_reload(entry.entry_id)
    await _settle(hass)
    printer = _printer(entry)
    ledger = entry.runtime_data.ledger
    assert printer.ace_feeding_slot == 3  # slot 4
    cloud.jobs = [cp.job(progress=66, settings='{"supplies_usage": 22000}')]
    await _poll(hass, entry)
    forecast = ledger.forecast(printer)
    assert forecast is not None
    required = _entity(hass, entry, "job_filament_required")
    assert _state(hass, required) not in (STATE_UNAVAILABLE, "unknown")
    assert float(_state(hass, required)) == forecast.required
    insufficient = _entity(hass, entry, "job_filament_insufficient")
    assert _state(hass, insufficient) == "off"
    # The job ends: charged to slot 4 (store key "3"), under its reel.
    cloud.jobs[0]["print_status"] = 2
    await _poll(hass, entry)
    slots = ledger.data["printers"][str(PID)]["slots"]
    assert slots["3"]["filament_used_g"] > 0
    assert slots["3"]["spool_signature"] == spool_signature(
        PLA_PLUS, rgb_to_hex(COLOURS[3]), "PP3"
    )
    assert all(
        slots.get(key, {}).get("filament_used_g", 0.0) == 0.0 for key in ("0", "1", "2")
    )
    assert float(_state(hass, remaining)) == pytest.approx(
        ledger.slot_remaining(printer, 4), abs=0.05
    )


@pytest.mark.parametrize("box_id", [-1, 0])
async def test_d48_charged_exactly_as_a_box_with_id_0(
    hass: HomeAssistant, cloud: FakeCloud, box_id: int
) -> None:
    """The ledger after the #64 job is the same whatever the box's id."""
    cloud.printers[PID] = kobra_x_64(box_id)
    entry = await _cloud(hass)
    cloud.jobs[0]["print_status"] = 2
    await _poll(hass, entry)
    slots = entry.runtime_data.ledger.data["printers"][str(PID)]["slots"]
    charged = {key: slot["filament_used_g"] for key, slot in slots.items()}
    assert charged.pop("3") > 0
    assert set(charged.values()) <= {0.0}
    assert slots["3"]["spool_signature"] == spool_signature(
        PLA_PLUS, rgb_to_hex(COLOURS[3]), "PP3"
    )


async def test_d48_a_report_naming_id_minus_1_updates_that_box(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """From the cloud record alone (no MQTT report yet), then pushed reports
    naming ``id: -1``: each updates that box and adds no second one."""
    cloud.printers[PID] = kobra_x_64()
    entry = await _cloud(hass)
    printer = _printer(entry)
    assert [box.id for box in printer.state.ace_boxes] == [-1]
    temperature = _entity(hass, entry, "ace_current_temperature")
    cloud.feed(
        cp.mqtt("multiColorBox", "autoUpdateInfo", "done", {"id": -1, "temp": 41})
    )
    await _settle(hass)
    assert [box.id for box in printer.state.ace_boxes] == [-1]
    assert _state(hass, temperature) == "41.0"
    # A drying report naming the box by id.
    cloud.feed(
        cp.mqtt(
            "multiColorBox",
            "autoUpdateDryStatus",
            "success",
            {
                "multi_color_box": [
                    {
                        "id": -1,
                        "drying_status": {
                            "duration": 240,
                            "humidity": 30,
                            "remain_time": 200,
                            "status": 1,
                            "target_temp": 45,
                        },
                    }
                ]
            },
        )
    )
    await _settle(hass)
    assert [box.id for box in printer.state.ace_boxes] == [-1]
    assert _state(hass, _entity(hass, entry, "dry_status_is_drying")) == "on"
    assert _state(hass, _entity(hass, entry, "dry_status_remaining_time")) == "200"
    # The full list, then the next poll: still one box.
    cloud.feed(
        cp.mqtt(
            "multiColorBox",
            "getInfo",
            "success",
            {"multi_color_box": [box_64(temp=38)]},
        )
    )
    await _settle(hass)
    await _poll(hass, entry)
    assert [box.id for box in printer.state.ace_boxes] == [-1]
    assert len(printer.cloud.ace_units) == 1
    assert _state(hass, _entity(hass, entry, "ace_spools")) == "active"
    assert _state(hass, _entity(hass, entry, "ace_loaded_slot")) == "4"


async def test_d48_one_box_kobra_x_untagged_channel_marks_its_slot(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """D4 stands for a one-box Kobra X: channel 3 marks slot 3."""
    cloud.printers[PID] = kobra_x_64()
    entry = await _cloud(hass)
    loaded = _entity(hass, entry, "ace_loaded_slot")
    assert _state(hass, loaded) == "4"
    cloud.feed(cp.mqtt("print", "update", "updated", {"channel_no": 3}))
    await _settle(hass)
    assert _state(hass, loaded) == "3"
    assert _printer(entry).ace_feeding_slot == 2
    # A cloud refresh does not put the record's slot back (D12).
    await _poll(hass, entry)
    assert _state(hass, loaded) == "3"


def _last(cloud: FakeCloud, name: str) -> tuple[tuple[Any, ...], dict[str, Any]]:
    for order, args, kwargs in reversed(cloud.orders):
        if order == name:
            return args, kwargs
    raise AssertionError(name)


async def test_d48_orders_name_the_first_box_0(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Drying, retract and auto-refill on the #64 box send box 0."""
    cloud.printers[PID] = kobra_x_64()
    entry = await _cloud(hass)

    async def press(key: str) -> None:
        await hass.services.async_call(
            "button", "press", {"entity_id": _entity(hass, entry, key)}, blocking=True
        )
        await _settle(hass)

    await press("drying_start")
    args, _ = _last(cloud, "ace_start_drying")
    assert args == (PID, 0)
    await press("drying_stop")
    assert _last(cloud, "ace_stop_drying") == ((PID, [0]), {})
    await press("ace_retract")
    assert _last(cloud, "ace_retract") == ((PID,), {"box_id": 0})
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": _entity(hass, entry, "multi_color_box_runout_refill")},
        blocking=True,
    )
    await _settle(hass)
    assert _last(cloud, "ace_set_auto_refill") == ((PID, 0, False), {})
    await hass.services.async_call(
        DOMAIN,
        "multi_color_box_filament_retract",
        {"config_entry": entry.entry_id, "printer_id": PID, "box_id": 0},
        blocking=True,
    )
    await _settle(hass)
    assert _last(cloud, "ace_retract") == ((PID,), {"box_id": 0})


async def test_d48_lan_orders_name_the_first_box_0(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """Over LAN too: the #64 box, reported with ``id: -1``, is the first
    ACE, its device the feeder, and its orders name box 0."""
    printer.info = payloads.connection_info(model_id=KOBRA_X)
    box = payloads.box(
        -1,
        model_id=40002,
        loaded_slot=3,
        auto_feed=1,
        slots=[payloads.slot(i, type=PLA_PLUS, status=5) for i in range(4)],
    )
    printer.connect_payloads.append(payloads.ace(box))
    entry = await setup_entry(hass, lan_entry())
    await _settle(hass)
    spools = _entity(hass, entry, "ace_spools")
    assert _state(hass, spools) == "active"
    assert _attrs(hass, spools)["box_info"]["box_id"] == -1
    assert _state(hass, _entity(hass, entry, "ace_loaded_slot")) == "4"
    device = find_device(hass, f"None-{_printer(entry).printer_id}-ace0")
    assert device is not None
    assert (device.name, device.model) == (
        "Anycubic Kobra S1 Feeder",
        "Built-in feeder",
    )
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": _entity(hass, entry, "drying_stop")},
        blocking=True,
    )
    await _settle(hass)
    kind, action, data = printer.client.commands[-1]
    assert (kind, action) == ("multiColorBox", "setDry")
    assert data["multi_color_box"][0]["id"] == 0
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": _entity(hass, entry, "multi_color_box_runout_refill")},
        blocking=True,
    )
    await _settle(hass)
    assert printer.client.commands[-1] == (
        "multiColorBox",
        "setAutoFeed",
        {"multi_color_box": [{"id": 0, "auto_feed": 0}]},
    )


# == D48: two boxes, ids -1 and 0 =====================================================


def _cloud_printer() -> Printer:
    printer = Printer(
        identity=PrinterIdentity(
            printer_id=PID,
            mac=payloads.MAC_UID,
            name="Kobra",
            model_name="Anycubic Kobra S1",
            model_id=cp.MACHINE_TYPE,
            material_type="Filament",
            host=payloads.HOST,
        ),
        info_seen=True,
        source="cloud",
    )
    cloud_state.ensure_cloud(printer)
    return printer


def _two_boxes(first: dict[str, Any], second: dict[str, Any]) -> PrinterDetail:
    return PrinterDetail.from_data(
        cp.detail(
            multi_color_box=[first, second],
            multi_color_box_version=[
                {"box_name": "ACE 2 Pro", "firmware_version": "1.1", "box_id": -1},
                {"box_name": "ACE 2 Pro", "firmware_version": "2.2", "box_id": 0},
            ],
        )
    )


def _message(action: str, data: Any) -> Any:
    message = parse_cloud_message(
        cp.topic("multiColorBox"), cp.mqtt("multiColorBox", action, "done", data)
    )
    assert message is not None
    return message


def test_d48_two_boxes_minus_1_and_0_map_by_place() -> None:
    """The first box (id -1) is the first ACE, the second (id 0) the second,
    and each report updates its own box."""
    printer = _cloud_printer()
    cloud_state.apply_detail(
        printer,
        _two_boxes(
            cp.ace_box(-1, loaded_slot=-1, temp=30, slots=_slots(status=4)),
            cp.ace_box(0, loaded_slot=2, temp=35, model_id=40002),
        ),
    )
    assert [box.id for box in printer.state.ace_boxes] == [-1, 0]
    assert printer.box_info(0)["box_id"] == -1
    assert printer.box_info(1)["box_id"] == 0
    assert printer.ace_temperature(0) == 30
    assert printer.ace_temperature(1) == 35
    assert printer.ace_model(1) == "ACE 2 Pro"
    assert printer.spool_info(0)[0]["material_type"] == PLA_PLUS
    assert printer.spool_info(1)[0]["material_type"] == "PLA"
    # The second box feeds its slot 3: slot 7 across units.
    assert printer.ace_loaded_slots == (6,)
    # Firmware entries by the box each names.
    assert printer.ace_firmware_record(0).firmware_version == "1.1"
    assert printer.ace_firmware_record(1).firmware_version == "2.2"
    # A report naming id 0 updates the second box; one naming -1 the first.
    cloud_state.apply_message(
        printer, _message("autoUpdateInfo", {"id": 0, "temp": 44})
    )
    cloud_state.apply_message(
        printer, _message("autoUpdateInfo", {"id": -1, "temp": 22})
    )
    assert [box.id for box in printer.state.ace_boxes] == [-1, 0]
    assert (printer.ace_temperature(0), printer.ace_temperature(1)) == (22, 44)
    # A new slot the second box reports itself retires a feed on it, not
    # on the first (D10, D12).
    cloud_state.apply_message(
        printer, _message("autoUpdateInfo", {"id": 0, "loaded_slot": 2})
    )
    cloud_state.apply_message(
        printer, _message("autoUpdateInfo", {"id": -1, "loaded_slot": -1})
    )
    printer.note_feed(FilamentFeed(FeedSource.ACE, 1, unit_no=2))
    assert printer.fed_slots == {0: None, 1: 1}
    assert printer.ace_loaded_slot_index(1) == 1
    cloud_state.apply_message(
        printer, _message("autoUpdateInfo", {"id": 0, "loaded_slot": 3})
    )
    assert printer.fed_slots == {0: None}
    assert printer.ace_loaded_slot_index(1) == 3
    assert printer.ace_loaded_slot_index(0) is None
    printer.note_feed(FilamentFeed(FeedSource.ACE, 0, unit_no=1))
    assert printer.fed_slots == {0: 0, 1: None}
    cloud_state.apply_message(
        printer, _message("autoUpdateInfo", {"id": -1, "loaded_slot": 1})
    )
    assert printer.fed_slots == {1: None}
    assert printer.ace_loaded_slot_index(0) == 1
    # The next poll updates each box by its id, adds none, keeps places.
    cloud_state.apply_detail(
        printer,
        _two_boxes(
            cp.ace_box(-1, loaded_slot=-1, temp=31, slots=_slots(status=4)),
            cp.ace_box(0, loaded_slot=2, temp=36, model_id=40002),
        ),
    )
    assert [box.id for box in printer.state.ace_boxes] == [-1, 0]
    assert (printer.ace_temperature(0), printer.ace_temperature(1)) == (31, 36)
    # D12: the slots the boxes reported themselves stand.
    assert printer.ace_loaded_slot_index(0) == 1
    assert printer.ace_box(1).loaded_slot_raw == 3


async def test_d48_two_boxes_minus_1_and_0_feed_their_entities(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Through Home Assistant: the box listed first (id -1) feeds the
    ``ace_…`` entities, the second (id 0) the ``secondary_…`` ones, and a
    report naming either id updates that box's entities."""
    cloud.printers[PID]["multi_color_box_version"] = [
        {"box_name": "ACE 2 Pro", "firmware_version": "1.1", "box_id": -1},
        {"box_name": "ACE 2 Pro", "firmware_version": "2.2", "box_id": 0},
    ]
    cloud.printers[PID]["multi_color_box"] = [
        cp.ace_box(-1, temp=30, model_id=40002),
        cp.ace_box(0, temp=35, model_id=40002, loaded_slot=-1),
    ]
    entry = await _cloud(hass)
    first = _entity(hass, entry, "ace_spools")
    second = _entity(hass, entry, "secondary_ace_spools")
    assert _attrs(hass, first)["box_info"]["box_id"] == -1
    assert _attrs(hass, second)["box_info"]["box_id"] == 0
    assert _state(hass, _entity(hass, entry, "ace_loaded_slot")) == "2"
    assert _state(hass, _entity(hass, entry, "secondary_ace_loaded_slot")) == (
        STATE_UNAVAILABLE
    )
    first_temp = _entity(hass, entry, "ace_current_temperature")
    second_temp = _entity(hass, entry, "secondary_ace_current_temperature")
    assert (_state(hass, first_temp), _state(hass, second_temp)) == ("30.0", "35.0")
    for box_id, temp in ((0, 44), (-1, 22)):
        cloud.feed(
            cp.mqtt(
                "multiColorBox", "autoUpdateInfo", "done", {"id": box_id, "temp": temp}
            )
        )
        await _settle(hass)
    assert (_state(hass, first_temp), _state(hass, second_temp)) == ("22.0", "44.0")
    assert (
        _attrs(hass, _entity(hass, entry, "multi_color_box_fw_version"))[
            "installed_version"
        ]
        == "1.1"
    )
    assert (
        _attrs(hass, _entity(hass, entry, "secondary_multi_color_box_fw_version"))[
            "installed_version"
        ]
        == "2.2"
    )


def test_d48_the_printer_list_row_matches_by_id_in_any_order() -> None:
    """A row listing the boxes the other way round updates each by its id
    and moves none (D37 with ids -1 and 0)."""
    printer = _cloud_printer()
    cloud_state.apply_detail(
        printer,
        _two_boxes(cp.ace_box(-1, temp=30), cp.ace_box(0, temp=35)),
    )
    row = PrinterSummary.from_data(
        {
            "id": PID,
            "name": "Kobra",
            "multi_color_box": [cp.ace_box(0, temp=45), cp.ace_box(-1, temp=40)],
        }
    )
    cloud_state.apply_printer_row(printer, row)
    assert [box.id for box in printer.state.ace_boxes] == [-1, 0]
    assert (printer.ace_temperature(0), printer.ace_temperature(1)) == (40, 45)
    unit = printer.cloud_unit(1)
    assert unit is not None
    assert unit.id == 0


def test_d48_firmware_progress_by_place() -> None:
    """A firmware report for the box with id -1's topic number, and the
    records' entries, land on the box at that place (B15-Q2)."""
    printer = _cloud_printer()
    cloud_state.apply_detail(
        printer, _two_boxes(cp.ace_box(-1), cp.ace_box(0, model_id=40002))
    )
    cloud = printer.cloud
    assert cloud is not None
    assert sorted(cloud.ace_firmware) == [0, 1]
    # An entry naming an id no box carries is the box at its own place.
    record = PrinterDetail.from_data(
        cp.detail(
            multi_color_box=[cp.ace_box(-1)],
            multi_color_box_version=[
                {"box_name": "ACE 2 Pro", "firmware_version": "3.3", "box_id": 7}
            ],
        )
    )
    single = _cloud_printer()
    cloud_state.apply_detail(single, record)
    info = single.ace_firmware_record(0)
    assert info is not None
    assert info.firmware_version == "3.3"
    assert single.ace_firmware_record(1) is None


def test_d48_boxes_sharing_an_id_or_without_one_go_by_place() -> None:
    """Where ids cannot tell boxes apart, place decides."""
    assert place_of_id([-1, 0], -1, None) == 0
    assert place_of_id([-1, 0], 0, None) == 1
    assert place_of_id([-1, 0], 5, 1) == 1
    assert place_of_id([3, 3], 3, 1) == 1
    assert place_of_id([None, None], None, 0) == 0
    printer = _cloud_printer()
    cloud_state.apply_detail(
        printer,
        PrinterDetail.from_data(
            cp.detail(multi_color_box=[cp.ace_box(3, temp=20), cp.ace_box(3, temp=25)])
        ),
    )
    assert [box.temp for box in printer.state.ace_boxes] == [20, 25]
    assert len(printer.cloud.ace_units) == 2
    # The next record goes by place too, and takes none away.
    cloud_state.apply_detail(
        printer,
        PrinterDetail.from_data(cp.detail(multi_color_box=[cp.ace_box(3, temp=21)])),
    )
    assert [box.temp for box in printer.state.ace_boxes] == [21, 25]
    unit = printer.cloud_unit(0)
    assert unit is not None
    assert unit.temp == 21
    second = printer.cloud_unit(1)
    assert second is not None
    assert second.temp == 25


def test_d48_a_box_the_cloud_does_not_list_has_no_record() -> None:
    """A box known only from the printer's reports has no cloud record,
    even beside a record at its place naming another box."""
    printer = _cloud_printer()
    cloud_state.apply_detail(
        printer,
        PrinterDetail.from_data(
            cp.detail(multi_color_box=[cp.ace_box(-1), cp.ace_box(9)])
        ),
    )
    full_list = parse_cloud_message(
        cp.topic("multiColorBox"),
        cp.mqtt(
            "multiColorBox",
            "getInfo",
            "success",
            {"multi_color_box": [cp.ace_box(-1), cp.ace_box(4, temp=30)]},
        ),
    )
    assert full_list is not None
    cloud_state.apply_message(printer, full_list)
    assert [box.id for box in printer.state.ace_boxes] == [-1, 4]
    first = printer.cloud_unit(0)
    assert first is not None
    assert first.id == -1
    assert printer.cloud_unit(1) is None
    assert printer.cloud_unit(2) is None


def test_d48_two_records_with_the_box_id_go_by_place() -> None:
    """Two cloud records carrying the one box's id: the record at its place."""
    printer = _cloud_printer()
    cloud_state.apply_detail(
        printer,
        PrinterDetail.from_data(
            cp.detail(multi_color_box=[cp.ace_box(6, temp=20), cp.ace_box(5)])
        ),
    )
    cloud = printer.cloud
    assert cloud is not None
    first, second = cloud.ace_units
    cloud.ace_units = (dataclasses.replace(first, id=5), second)
    unit = printer.cloud_unit(1)
    assert unit is not None
    assert unit is second


def _ota(box_number: int, state: str, data: dict[str, Any]) -> Any:
    topic = cp.topic("ota").replace(
        "/ota/report", f"/ota/multiColorBox/{box_number}/report"
    )
    message = parse_cloud_message(topic, cp.mqtt("ota", "update", state, data))
    assert message is not None
    return message


async def test_d48_the_64_firmware_progress(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """The #64 box's firmware entity shows its entry and its progress."""
    cloud.printers[PID] = kobra_x_64()
    cloud.printers[PID]["multi_color_box_version"][0] |= {
        "need_update": 1,
        "target_version": "1.0.9",
    }
    entry = await _cloud(hass)
    firmware = _entity(hass, entry, "multi_color_box_fw_version")
    assert _state(hass, firmware) == "on"
    assert _attrs(hass, firmware)["latest_version"] == "1.0.9"
    await hass.services.async_call(
        "update", "install", {"entity_id": firmware}, blocking=True
    )
    await _settle(hass)
    args, _ = _last(cloud, "update_ace_firmware")
    assert args[1] == 0  # the order names the box by its place
    printer = _printer(entry)
    cloud_state.apply_message(printer, _ota(0, "downloading", {"progress": 40}))
    assert printer.cloud is not None
    assert printer.cloud.ace_progress(0).in_progress
    assert sorted(printer.cloud.ace_firmware) == [0]


def test_d48_no_firmware_entry_without_a_record() -> None:
    printer = _cloud_printer()
    assert printer.ace_firmware_record(0) is None
