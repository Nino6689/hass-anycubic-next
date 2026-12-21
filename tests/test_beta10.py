"""Beta 10: a report from 2.9.13-beta.3 (ACCEPTANCE.md D43).

Each test is named after the item and point it accepts. Box reports run
through anycubic-lan's parser (the LAN path) and the printer detail and
printer list through anycubic-cloud-client's (the cloud polls).
"""

from __future__ import annotations

from typing import Any

from anycubic_cloud_client import PaintInfo, PrinterDetail, PrinterSummary
from homeassistant.core import HomeAssistant
import pytest

from custom_components.anycubic_cloud import cloud_state
from custom_components.anycubic_cloud.filament import grams_from_length
from custom_components.anycubic_cloud.ledger import FilamentLedger
from custom_components.anycubic_cloud.model import CloudData, Printer

from . import cloud_payloads as cp, payloads
from .test_ledger import PID, feed, make_printer

HS = "PLA High Speed"
FINISHED = {"state": "finished", "print_status": 2}

# hass-anycubic #51 (Kobra 4 + two ACE 2 Pro): the reels of slots 1-8.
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
LOADED = 5
"""Status 5: on an ACE 2 Pro, a reel in the slot, feeding or not."""


# == helpers ===========================================================================


def _box(
    box_id: int, loaded_slot: int, statuses: tuple[int, ...] = (LOADED,) * 4
) -> dict[str, Any]:
    """An ACE 2 Pro of four reels; every slot in status 5 by default."""
    return payloads.box(
        box_id,
        model_id=40002,
        loaded_slot=loaded_slot,
        slots=[
            payloads.slot(
                index,
                type=HS,
                color=REELS[box_id * 4 + index],
                sku=f"HS{box_id}{index}",
                status=status,
                edit_status=1,
            )
            for index, status in enumerate(statuses)
        ],
    )


def _boxes(
    first: int, second: int, first_statuses: tuple[int, ...] = (LOADED,) * 4
) -> dict[str, Any]:
    return payloads.ace(_box(0, first, first_statuses), _box(1, second))


def _feeding(first: int, second: int, **changes: Any) -> int | None:
    printer = make_printer()
    feed(printer, _boxes(first, second, **changes))
    return printer.ace_feeding_slot


def _job(usage: float, **changes: Any) -> dict[str, Any]:
    return payloads.info(
        project=payloads.job(task_id="-1", supplies_usage=usage, **changes)
    )


def _paint(index: int, grams: float, color: list[int]) -> PaintInfo:
    info = PaintInfo.from_data(
        {
            "paint_index": index,
            "filament_used": grams,
            "paint_color": color,
            "material_type": "PLA",
        }
    )
    assert info is not None
    return info


class _PaintedPrinter(Printer):
    """A LAN-fed printer carrying a cloud job's per-material breakdown."""

    __slots__ = ("paints",)

    @property
    def job_paints(self) -> tuple[PaintInfo, ...]:
        return self.paints


# The report's four colours, mapped by hand to slots 1, 2, 5 and 6; only the
# last equals its reel exactly (so only slot 6 was charged in 2.9.13-beta.3).
REPORT_JOB = (
    _paint(0, 2.54, [240, 240, 237]),
    _paint(1, 1.06, [225, 6, 1]),
    _paint(2, 2.66, [255, 115, 57]),
    _paint(3, 1.94, REELS[5]),
)


def _painted() -> _PaintedPrinter:
    base = make_printer()
    printer = _PaintedPrinter(identity=base.identity, info_seen=True)
    printer.paints = REPORT_JOB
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


def _used(ledger: FilamentLedger) -> dict[int, float]:
    slots = ledger.data["printers"].get(str(PID), {}).get("slots", {})
    return {
        int(index): slot["filament_used_g"]
        for index, slot in slots.items()
        if slot.get("filament_used_g")
    }


def _grams(length: float) -> float:
    return round(grams_from_length(length, HS), 2)


# == D43: a slot in status 5 names the feeding slot only when it alone says so =========


@pytest.mark.parametrize(
    ("first", "second", "feeding"),
    [
        (-1, 0, 4),  # slot 5
        (-1, 1, 5),  # slot 6
        (1, -1, 1),  # slot 2
        (-1, -1, None),
    ],
)
def test_d43_two_units_every_slot_in_status_5(
    first: int, second: int, feeding: int | None
) -> None:
    """Two units of four reels each, every slot in status 5: only a unit's
    own ``loaded_slot`` names the feeding slot."""
    printer = make_printer()
    feed(printer, _boxes(first, second))
    assert printer.ace_feeding_slot == feeding
    assert printer.ace_loaded_slots == (() if feeding is None else (feeding,))


def test_d43_the_first_unit_has_no_loaded_slot_beside_the_second() -> None:
    """The first unit at -1 reads no loaded slot (``box_info`` and the
    ``ace_loaded_slot`` sensor's index) whether or not the second feeds."""
    for second in (-1, 0, 3):
        printer = make_printer()
        feed(printer, _boxes(-1, second))
        assert printer.ace_loaded_slot_index(0) is None
        info = printer.box_info(0)
        assert info is not None
        assert info["loaded_slot"] is None


def test_d43_one_unit_every_slot_in_status_5_has_no_loaded_slot() -> None:
    printer = make_printer()
    feed(printer, payloads.ace(_box(0, -1)))
    assert printer.ace_loaded_slot_index(0) is None
    assert printer.ace_loaded_slots == ()
    assert printer.ace_feeding_slot is None


@pytest.mark.parametrize(
    "statuses",
    [(LOADED, LOADED, 4, 4), (4, LOADED, 4, LOADED), (4, 4, 4, 4)],
)
def test_d43_two_or_no_slots_in_status_5_name_none(
    statuses: tuple[int, ...],
) -> None:
    printer = make_printer()
    feed(printer, payloads.ace(_box(0, -1, statuses)))
    assert printer.ace_loaded_slot_index(0) is None


def test_d43_kobra_s1_one_ace_pro_b15_holds() -> None:
    """A Kobra S1 with one ACE Pro, ``loaded_slot`` -1 and statuses
    ``[4, 4, 5, 4]``: still slot 3 (B15)."""
    printer = make_printer()
    slots = [payloads.slot(i, status=s) for i, s in enumerate((4, 4, LOADED, 4))]
    feed(printer, payloads.ace(payloads.box(0, loaded_slot=-1, slots=slots)))
    assert printer.ace_loaded_slot_index(0) == 2
    assert printer.ace_feeding_slot == 2
    info = printer.box_info(0)
    assert info is not None
    assert info["loaded_slot"] == 3


def test_d43_one_status_5_slot_gives_way_to_the_second_units_own() -> None:
    """The first unit ``[4, 5, 4, 4]`` at -1, the second at 3: slot 8."""
    assert _feeding(-1, 3, first_statuses=(4, LOADED, 4, 4)) == 7
    # With the second at -1 the first's one status-5 slot stands (B15).
    assert _feeding(-1, -1, first_statuses=(4, LOADED, 4, 4)) == 1


def test_b10_a1_the_second_unit_on_its_first_slot() -> None:
    """B10-A1: "0 or more" includes 0. The first unit ``[4, 5, 4, 4]`` at -1,
    the second unit's own ``loaded_slot`` 0: slot 5, and the first unit has
    no loaded slot (with "above 0" it would claim its slot 2 and, two units
    reporting, D36 would name none)."""
    printer = make_printer()
    feed(printer, _boxes(-1, 0, first_statuses=(4, LOADED, 4, 4)))
    assert printer.ace_loaded_slot_index(0) is None
    assert printer.ace_loaded_slot_index(1) == 0
    assert printer.ace_feeding_slot == 4


def test_d43_own_loaded_slot_and_feed_reports_unchanged() -> None:
    """A unit's own ``loaded_slot`` of 0 or more, and the slot the printer's
    last feed report named (D10, D13), are unchanged."""
    no_reel = (4, 4, 4, 4)  # no status 5 on the first unit: no fallback either way
    assert _feeding(2, -1) == 2
    assert _feeding(-1, 2, first_statuses=no_reel) == 6
    assert _feeding(0, 2) is None  # both report one: D36 guesses nothing
    printer = make_printer()
    feed(printer, _boxes(-1, -1))
    printer.fed_slots = {0: 3, 1: None}  # as note_feed leaves it (D10, D13)
    assert printer.ace_feeding_slot == 3
    printer.fed_slots = {0: None, 1: 2}
    assert printer.ace_feeding_slot == 6


def test_d43_the_cloud_polls_of_the_report() -> None:
    """The printer detail names the first unit, the printer list both, every
    reel in status 5. The mid-print file (first 1, second -1): slot 2. The
    second feeding (first -1, second 0 then 1): slots 5 and 6. Neither: none."""

    def unit(box_id: int, loaded_slot: int) -> dict[str, Any]:
        unit = cp.ace_box(box_id, model_id=40002, loaded_slot=loaded_slot)
        for slot in unit["slots"]:
            slot["status"] = LOADED
        return unit

    def row(first: int, second: int) -> PrinterSummary:
        return PrinterSummary.from_data(
            {
                "id": cp.PRINTER_ID,
                "name": "Kobra 4",
                "device_status": 1,
                "is_printing": 2,
                "max_box_num": 2,
                "multi_color_box": [unit(0, first), unit(1, second)],
            }
        )

    printer = make_printer()
    printer.source = "cloud"
    printer.cloud = CloudData()
    record = cp.detail()
    record["multi_color_box"] = unit(0, -1)
    record["max_box_num"] = 2
    cloud_state.apply_detail(printer, PrinterDetail.from_data(record))
    assert printer.ace_feeding_slot is None  # one unit, every slot in status 5
    for (first, second), feeding in (
        ((1, -1), 1),
        ((-1, -1), None),
        ((-1, 0), 4),
        ((-1, 1), 5),
        ((-1, -1), None),
    ):
        cloud_state.apply_printer_row(printer, row(first, second))
        assert printer.ace_feeding_slot == feeding, (first, second)


async def test_d43_neither_unit_feeding_charges_no_reel(
    ledger: FilamentLedger,
) -> None:
    """Both units at -1, every slot in status 5, while the job rises: charged
    to no reel, and no slot is remembered as feeding."""
    printer = make_printer()
    _run(
        ledger,
        printer,
        _boxes(-1, -1),
        _job(0),
        _job(2000),
        _job(4000),
        _job(4000, **FINISHED),
    )
    assert _used(ledger) == {}
    assert ledger.last_job_filament(PID) is None


async def test_d43_the_51_print_through_the_ledger(ledger: FilamentLedger) -> None:
    """The four-colour print: heating with neither unit feeding, the
    mid-print file (first unit on its slot 2), neither between colour
    changes, then the second unit on its slots 1 and 2. Slots 5 and 6 are
    charged, and slot 1 is never charged for the polls when neither feeds."""
    printer = _painted()
    _run(
        ledger,
        printer,
        _boxes(-1, -1),
        _job(0),
        _job(500),  # neither feeds: no slot known yet
        _boxes(1, -1),  # the mid-print file
        _job(1500),
        _boxes(-1, -1),
        _job(2000),  # neither: the last slot seen keeps it (D24)
        _boxes(-1, 0),
        _job(3000),
        _boxes(-1, -1),
        _job(3500),
        _boxes(-1, 1),
        _job(4500),
        _job(4500, **FINISHED),
    )
    used = _used(ledger)
    assert 0 not in used
    # Fed 1500 mm from slot 2, 1500 from slot 5, 1000 from slot 6.
    assert used.keys() == {1, 4, 5}
    assert used[1] == pytest.approx(_grams(4500 * 0.375), abs=0.011)
    assert used[4] == pytest.approx(_grams(4500 * 0.375), abs=0.011)
    assert used[5] == pytest.approx(_grams(4500 * 0.25), abs=0.011)
