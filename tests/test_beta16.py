"""Beta 16: the Kobra X camera light (ACCEPTANCE.md D49).

A Kobra X reports two lights, type 1 (the head light) and type 3 (the camera
light). ``printer_light`` stays the lowest type; ``camera_light`` is type 3,
on a printer whose known light types hold 3 and a lower one. LAN reports run
through anycubic-lan's parser and state merge, cloud reports through
anycubic-cloud-client's parser, as everywhere else in these tests.
"""

from __future__ import annotations

from typing import Any

from anycubic_lan import Light, PrinterState
from homeassistant.components.light import ATTR_SUPPORTED_COLOR_MODES, ColorMode
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.anycubic_cloud.const import DOMAIN
from custom_components.anycubic_cloud.model import Printer, PrinterIdentity

from . import cloud_payloads as cp, payloads
from .cloud_fakes import FakeCloud
from .conftest import MockPrinter, account_entry, lan_entry, setup_entry

LAN_PID = payloads.PRINTER_ID
CAMERA_UID = f"{payloads.MAC_UID}-camera_light"
PRINTER_UID = f"{payloads.MAC_UID}-printer_light"
HEAD = 1
CAMERA = 3


def _kobra_x_lights(head: int = 1, camera: int = 0) -> dict[str, Any]:
    """A Kobra X light query (the #64 diagnostics): type 3, then type 1."""
    return payloads.lights(payloads.light(CAMERA, camera), payloads.light(HEAD, head))


def _light_control(light_type: int, on: int) -> dict[str, Any]:
    """A light ``control`` report: one light, not the whole list."""
    return payloads.envelope(
        "light",
        {"type": light_type, "status": on, "brightness": 100 if on else 0},
        action="control",
    )


def _connect_with(printer: MockPrinter, *lights: dict[str, Any]) -> None:
    """The stock fake printer, its light query replaced."""
    printer.connect_payloads = [
        payloads.info(),
        *lights,
        payloads.peripherals(),
        payloads.ai_settings(0),
    ]


def _store(pid: int, types: list[int]) -> dict[str, Any]:
    """A capability store as 2.x and every 3.0 beta write it (COMPAT §6)."""
    return {
        "version": 1,
        "minor_version": 1,
        "key": "",
        "data": {"printers": {str(pid): {"light_types": types}}},
    }


def _entity_id(hass: HomeAssistant, unique_id: str) -> str | None:
    return er.async_get(hass).async_get_entity_id("light", DOMAIN, unique_id)


def _light(hass: HomeAssistant, unique_id: str) -> str:
    entity_id = _entity_id(hass, unique_id)
    assert entity_id is not None, unique_id
    return entity_id


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


async def _settle(hass: HomeAssistant) -> None:
    await hass.async_block_till_done(wait_background_tasks=True)


async def _switch(hass: HomeAssistant, service: str, entity_id: str) -> None:
    await hass.services.async_call(
        "light", service, {"entity_id": entity_id}, blocking=True
    )


def _order(on: bool, light_type: int) -> tuple[str, str, dict[str, int]]:
    """The LAN light order (§2.16): on 1/100, off 0/0."""
    return (
        "light",
        "control",
        {"type": light_type, "status": int(on), "brightness": 100 if on else 0},
    )


# == the rule, on the model ===========================================================


def _printer(live: tuple[int, ...] = (), remembered: tuple[int, ...] = ()) -> Printer:
    printer = Printer(
        identity=PrinterIdentity(
            printer_id=1,
            mac="AA",
            name="P",
            model_name="",
            model_id=0,
            material_type=None,
            host="",
        ),
        state=PrinterState(lights=tuple(Light(type=t, on=True) for t in live)),
    )
    printer.remembered_light_types = frozenset(remembered)
    return printer


@pytest.mark.parametrize(
    ("live", "remembered", "expected"),
    [
        ((1, 3), (), True),  # Kobra X, reported now
        ((), (1, 3), True),  # Kobra X, remembered
        ((1,), (3,), True),  # one reported, one remembered
        ((3,), (1,), True),
        ((1, 2, 3), (), True),  # D49 as amended: 1 and 3, whatever else
        ((2,), (1, 3), True),
        ((2, 3), (), False),  # the real Kobra S1's query (D49 as amended)
        ((), (2, 3), False),  # the real Kobra S1's store
        ((2,), (3,), False),
        ((2,), (), False),  # Kobra S1
        ((3,), (), False),  # Photon P1 Max: type 3 is its printer light
        ((3, 4), (), False),  # no lower type
        ((1,), (), False),
        ((), (), False),  # no light reported
    ],
)
def test_d49_rule(
    live: tuple[int, ...], remembered: tuple[int, ...], expected: bool
) -> None:
    assert _printer(live, remembered).has_camera_light is expected


def test_d49_state_is_type_3s_own() -> None:
    printer = _printer(remembered=(1, 3))
    assert printer.camera_light_on is None  # remembered, not reported
    assert printer.light_type == 1
    printer.state = PrinterState(lights=(Light(type=3, on=True),))
    assert printer.camera_light_on is True
    assert printer.light_on is None  # type 1 has not reported


# == through Home Assistant, over LAN =================================================


async def test_d49_kobra_x_query(hass: HomeAssistant, printer: MockPrinter) -> None:
    """Types 3 (off) and 1 (on): ``printer_light`` on, ``camera_light`` off."""
    _connect_with(printer, _kobra_x_lights(head=1, camera=0))
    entry = await setup_entry(hass, lan_entry())
    head = _light(hass, PRINTER_UID)
    camera = _light(hass, CAMERA_UID)
    assert _state(hass, head) == STATE_ON
    assert _state(hass, camera) == STATE_OFF
    # Named "Camera Light", on the printer device, on/off only.
    registry = er.async_get(hass)
    item = registry.async_get(camera)
    assert item is not None
    assert item.translation_key == "camera_light"
    assert item.config_entry_id == entry.entry_id
    head_item = registry.async_get(head)
    assert head_item is not None
    assert item.device_id == head_item.device_id
    state = hass.states.get(camera)
    assert state is not None
    assert state.attributes["friendly_name"].endswith(" Camera Light")
    assert state.attributes[ATTR_SUPPORTED_COLOR_MODES] == [ColorMode.ONOFF]
    assert camera == "light.anycubic_kobra_s1_camera_light"


async def test_d49_reports_change_their_own_light(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """Type 3 on changes only ``camera_light``; type 1 off only
    ``printer_light``."""
    _connect_with(printer, _kobra_x_lights(head=1, camera=0))
    await setup_entry(hass, lan_entry())
    head = _light(hass, PRINTER_UID)
    camera = _light(hass, CAMERA_UID)
    printer.client.feed(_light_control(CAMERA, 1))
    await _settle(hass)
    assert _state(hass, camera) == STATE_ON
    assert _state(hass, head) == STATE_ON
    printer.client.feed(_light_control(HEAD, 0))
    await _settle(hass)
    assert _state(hass, head) == STATE_OFF
    assert _state(hass, camera) == STATE_ON
    printer.client.feed(_light_control(CAMERA, 0))
    await _settle(hass)
    assert _state(hass, camera) == STATE_OFF
    assert _state(hass, head) == STATE_OFF


async def test_d49_lan_orders_name_their_own_type(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """``camera_light`` sends type 3, ``printer_light`` the lowest (1)."""
    _connect_with(printer, _kobra_x_lights())
    await setup_entry(hass, lan_entry())
    head = _light(hass, PRINTER_UID)
    camera = _light(hass, CAMERA_UID)
    for entity_id, light_type in ((camera, CAMERA), (head, HEAD)):
        await _switch(hass, "turn_on", entity_id)
        assert printer.client.commands[-1] == _order(True, light_type)
        await _switch(hass, "turn_off", entity_id)
        assert printer.client.commands[-1] == _order(False, light_type)


async def test_d49_a_2x_store_learns_type_3(
    hass: HomeAssistant, printer: MockPrinter, hass_storage: dict[str, Any]
) -> None:
    """A store holding ``[1]`` (a 2.x Kobra X install) gains 3 from a query
    naming both, and the entity is created then, not before."""
    entry = lan_entry()
    hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"] = _store(LAN_PID, [1])
    printer.connect_payloads = [payloads.info()]
    await setup_entry(hass, entry)
    head = _light(hass, PRINTER_UID)
    assert _state(hass, head) == STATE_UNKNOWN  # remembered, not reported
    assert _entity_id(hass, CAMERA_UID) is None
    printer.client.feed(_kobra_x_lights(head=0, camera=1))
    await _settle(hass)
    camera = _light(hass, CAMERA_UID)
    assert _state(hass, camera) == STATE_ON
    assert _state(hass, head) == STATE_OFF
    await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)
    stored = hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"]
    assert stored["version"] == 1
    assert stored["data"]["printers"][str(LAN_PID)]["light_types"] == [1, 3]


async def test_d49_after_a_reload_with_a_fresh_printer(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """Remembered types create it at setup; it reads unknown until type 3
    reports, and its orders still name type 3."""
    _connect_with(printer, _kobra_x_lights())
    entry = await setup_entry(hass, lan_entry())
    await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)
    printer.connect_payloads = [payloads.info()]
    await hass.config_entries.async_setup(entry.entry_id)
    await _settle(hass)
    camera = _light(hass, CAMERA_UID)
    assert _state(hass, camera) == STATE_UNKNOWN
    assert _state(hass, _light(hass, PRINTER_UID)) == STATE_UNKNOWN
    await _switch(hass, "turn_off", camera)
    assert printer.client.commands[-1] == _order(False, CAMERA)
    printer.client.feed(_light_control(CAMERA, 1))
    await _settle(hass)
    assert _state(hass, camera) == STATE_ON


async def test_d49_kobra_s1_has_no_camera_light(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """One light, type 2: no ``camera_light``; ``printer_light`` as before."""
    await setup_entry(hass, lan_entry())  # the stock fake printer: type 2
    assert _entity_id(hass, CAMERA_UID) is None
    head = _light(hass, PRINTER_UID)
    assert _state(hass, head) == STATE_ON
    await _switch(hass, "turn_off", head)
    assert printer.client.commands[-1] == _order(False, 2)


async def test_d49_type_3_alone_is_the_printer_light(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    """A printer reporting type 3 alone (Photon P1 Max): no ``camera_light``,
    and ``printer_light`` switches type 3 and follows its reports."""
    _connect_with(printer, payloads.lights(payloads.light(CAMERA, 0)))
    await setup_entry(hass, lan_entry())
    head = _light(hass, PRINTER_UID)
    assert _state(hass, head) == STATE_OFF
    await _switch(hass, "turn_on", head)
    assert printer.client.commands[-1] == _order(True, CAMERA)
    printer.client.feed(_light_control(CAMERA, 1))
    await _settle(hass)
    assert _state(hass, head) == STATE_ON
    assert _entity_id(hass, CAMERA_UID) is None


async def test_d49_no_light_no_camera_light(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    printer.connect_payloads = [payloads.info()]
    await setup_entry(hass, lan_entry())
    assert _state(hass, _light(hass, PRINTER_UID)) == STATE_UNAVAILABLE
    assert _entity_id(hass, CAMERA_UID) is None


async def test_d49_upgrade_from_2x_keeps_the_entity(
    hass: HomeAssistant, printer: MockPrinter, hass_storage: dict[str, Any]
) -> None:
    """An entity 2.9.14-beta.2 registered (``<MAC>-camera_light``) is the
    same entity: its entity id and unique id are kept."""
    entry = lan_entry()
    entry.add_to_hass(hass)
    hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"] = _store(
        LAN_PID, [1, 3]
    )
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "light",
        DOMAIN,
        CAMERA_UID,
        suggested_object_id="kobra_x_camera_light",
        config_entry=entry,
    )
    assert old.entity_id == "light.kobra_x_camera_light"
    _connect_with(printer, _kobra_x_lights(head=1, camera=1))
    await hass.config_entries.async_setup(entry.entry_id)
    await _settle(hass)
    assert _entity_id(hass, CAMERA_UID) == old.entity_id
    item = registry.async_get(old.entity_id)
    assert item is not None
    assert item.unique_id == CAMERA_UID
    assert item.id == old.id
    assert _state(hass, old.entity_id) == STATE_ON
    lights = [
        e.unique_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if e.domain == "light"
    ]
    assert sorted(lights) == [CAMERA_UID, PRINTER_UID]


async def test_d49_a_registered_entity_waits_for_type_3(
    hass: HomeAssistant, printer: MockPrinter, hass_storage: dict[str, Any]
) -> None:
    """B16-Q2: an entity 2.x registered, on a store that does not name 3, is
    created only when type 3 is reported, with its registered entity id."""
    entry = lan_entry()
    entry.add_to_hass(hass)
    hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"] = _store(LAN_PID, [1])
    old = er.async_get(hass).async_get_or_create(
        "light",
        DOMAIN,
        CAMERA_UID,
        suggested_object_id="kobra_x_camera_light",
        config_entry=entry,
    )
    printer.connect_payloads = [payloads.info()]
    await hass.config_entries.async_setup(entry.entry_id)
    await _settle(hass)
    assert entry.runtime_data.primary.printer.has_camera_light is False
    state = hass.states.get(old.entity_id)
    assert state is None or state.state == STATE_UNAVAILABLE
    printer.client.feed(_kobra_x_lights(head=1, camera=1))
    await _settle(hass)
    assert _entity_id(hass, CAMERA_UID) == old.entity_id
    assert _state(hass, old.entity_id) == STATE_ON


# == D49 as amended: types 1 and 3, not 3 beside any lower type =====================


async def test_d49_amended_kobra_s1_query_naming_3_and_2(
    hass: HomeAssistant, printer: MockPrinter, hass_storage: dict[str, Any]
) -> None:
    """The real Kobra S1 names types 3 and 2: no ``camera_light``, and
    ``printer_light`` switches type 2 and follows type 2 alone."""
    _connect_with(
        printer, payloads.lights(payloads.light(CAMERA, 0), payloads.light(2, 1))
    )
    entry = await setup_entry(hass, lan_entry())
    assert _entity_id(hass, CAMERA_UID) is None
    head = _light(hass, PRINTER_UID)
    assert _state(hass, head) == STATE_ON
    for service, on in (("turn_off", False), ("turn_on", True)):
        await _switch(hass, service, head)
        assert printer.client.commands[-1] == _order(on, 2)
    printer.client.feed(_light_control(CAMERA, 0))
    await _settle(hass)
    assert _state(hass, head) == STATE_ON
    assert _entity_id(hass, CAMERA_UID) is None
    await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)
    stored = hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"]
    assert stored["data"]["printers"][str(LAN_PID)]["light_types"] == [2, 3]


async def test_d49_amended_kobra_s1_store_2_3(
    hass: HomeAssistant, printer: MockPrinter, hass_storage: dict[str, Any]
) -> None:
    """The live install's store, ``[2, 3]``: no ``camera_light`` at setup or
    after the query, and ``printer_light`` switches type 2."""
    entry = lan_entry()
    hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"] = _store(
        LAN_PID, [2, 3]
    )
    printer.connect_payloads = [payloads.info()]
    await setup_entry(hass, entry)
    assert _entity_id(hass, CAMERA_UID) is None
    head = _light(hass, PRINTER_UID)
    assert _state(hass, head) == STATE_UNKNOWN
    await _switch(hass, "turn_off", head)
    assert printer.client.commands[-1] == _order(False, 2)
    printer.client.feed(
        payloads.lights(payloads.light(CAMERA, 0), payloads.light(2, 1))
    )
    await _settle(hass)
    assert _entity_id(hass, CAMERA_UID) is None
    assert _state(hass, head) == STATE_ON


@pytest.mark.parametrize(
    ("stored", "query"),
    [
        ([1, 3], None),  # a Kobra X's store, nothing reported yet
        (None, (CAMERA, HEAD)),  # a Kobra X's query, nothing stored
        ([1, 2, 3], None),  # if ever seen
        (None, (CAMERA, 2, HEAD)),
    ],
)
async def test_d49_amended_types_1_and_3_still_create_it(
    hass: HomeAssistant,
    printer: MockPrinter,
    hass_storage: dict[str, Any],
    stored: list[int] | None,
    query: tuple[int, ...] | None,
) -> None:
    entry = lan_entry()
    if stored is not None:
        hass_storage[f"anycubic_cloud.capabilities.{entry.entry_id}"] = _store(
            LAN_PID, stored
        )
    if query is None:
        printer.connect_payloads = [payloads.info()]
    else:
        _connect_with(printer, payloads.lights(*(payloads.light(t, 1) for t in query)))
    await setup_entry(hass, entry)
    camera = _light(hass, CAMERA_UID)
    assert _state(hass, camera) == (STATE_UNKNOWN if query is None else STATE_ON)
    await _switch(hass, "turn_off", camera)
    assert printer.client.commands[-1] == _order(False, CAMERA)
    await _switch(hass, "turn_off", _light(hass, PRINTER_UID))
    assert printer.client.commands[-1] == _order(False, HEAD)


# == through Home Assistant, over the cloud ===========================================


def _cloud_last(cloud: FakeCloud, name: str) -> tuple[tuple[Any, ...], dict[str, Any]]:
    for order, args, kwargs in reversed(cloud.orders):
        if order == name:
            return args, kwargs
    raise AssertionError(f"{name} not sent: {cloud.order_names()}")


async def test_d49_cloud_learns_and_switches_type_3(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Over the cloud: a query naming 1 and 3 creates the entity at runtime;
    each light's order names its own type; a type 3 report changes only it."""
    cloud.printers[cp.PRINTER_ID]["is_printing"] = 2
    entry = await setup_entry(hass, account_entry())
    uid_prefix = entry.runtime_data.primary.printer.identity.mac
    camera_uid = f"{uid_prefix}-camera_light"
    head_uid = f"{uid_prefix}-printer_light"
    assert _entity_id(hass, camera_uid) is None
    cloud.feed(
        cp.mqtt(
            "light",
            "query",
            "done",
            {"lights": [{"type": 3, "status": 0}, {"type": 1, "status": 1}]},
        )
    )
    await _settle(hass)
    camera = _light(hass, camera_uid)
    head = _light(hass, head_uid)
    assert _state(hass, camera) == STATE_OFF
    assert _state(hass, head) == STATE_ON
    for entity_id, light_type in ((camera, CAMERA), (head, HEAD)):
        await _switch(hass, "turn_on", entity_id)
        assert _cloud_last(cloud, "set_light") == (
            (cp.PRINTER_ID, True, 100),
            {"light_type": light_type, "job_id": cp.JOB_ID},
        )
        await _switch(hass, "turn_off", entity_id)
        assert _cloud_last(cloud, "set_light") == (
            (cp.PRINTER_ID, False, 0),
            {"light_type": light_type, "job_id": cp.JOB_ID},
        )
    cloud.feed(
        cp.mqtt("light", "control", "done", {"type": 3, "status": 1, "brightness": 100})
    )
    await _settle(hass)
    assert _state(hass, camera) == STATE_ON
    assert _state(hass, head) == STATE_ON


async def test_d49_cloud_kobra_s1_has_no_camera_light(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    cloud.printers[cp.PRINTER_ID]["is_printing"] = 2  # the link is up (mode 1)
    entry = await setup_entry(hass, account_entry())
    mac = entry.runtime_data.primary.printer.identity.mac
    for lights in (
        [{"type": 2, "status": 1}],
        [{"type": 3, "status": 0}, {"type": 2, "status": 1}],  # D49 as amended
    ):
        cloud.feed(cp.mqtt("light", "query", "done", {"lights": lights}))
        await _settle(hass)
        assert _entity_id(hass, f"{mac}-camera_light") is None
        head = _light(hass, f"{mac}-printer_light")
        assert _state(hass, head) == STATE_ON
    await _switch(hass, "turn_on", head)
    assert _cloud_last(cloud, "set_light") == (
        (cp.PRINTER_ID, True, 100),
        {"light_type": 2, "job_id": cp.JOB_ID},
    )
