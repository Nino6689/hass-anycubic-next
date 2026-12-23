"""Beta 17: the diagnostics' account block keeps an allow-list (D50).

``cloud.account`` holds only the six keys of the account record that debug
how the account signs in; every other key, including any the cloud adds
later, is absent from the download, key and value. The rest of the download
is as in 3.0.0-beta.16.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.anycubic_cloud.diagnostics import (
    ACCOUNT_KEYS,
    async_get_config_entry_diagnostics,
)
from custom_components.anycubic_cloud.redact import REDACTED

from . import cloud_payloads as cp, payloads
from .cloud_fakes import FakeCloud
from .conftest import MockPrinter, account_entry, lan_entry, setup_entry

# The downloads of `FIXTURES` at 3.0.0-beta.16 (main at 3f4299a), each with
# `cloud.account` taken out: what D50 must leave unchanged.
BETA16_DOWNLOAD = Path(__file__).with_name("diagnostics_beta16.json")

KEPT = {
    "user_status": 1,
    "user_type": 2,
    "login_type": 3,
    "register_type": 4,
    "register_source": "kept-register-source",
    "uploadsize_status": 5,
}

# The other keys of a record shaped like the live one, each with a value
# found nowhere else in the download.
DROPPED: dict[str, Any] = {
    "id": 732951,  # the user id, as the cloud names it
    "user_id": 732952,
    "user_email": "d50-dropped@example.invalid",
    "user_nickname": "D50-NICKNAME",
    "birthday": "1931-07-29",
    "last_login_ip": "203.0.113.77",
    "casdoor_user_token": cp.jwt(sub="d50-casdoor"),
    "mobile": "+44-D50-MOBILE",
    "avatar": "https://cdn.example.invalid/d50-avatar.png",
    "sex": "D50-SEX",
    "last_login_time": 1766440001,
    "create_time": 1566440002,
    "create_day_time": 1566400003,
    "last_print_time": 1766430004,
    "score": 732953,
    "coin": 732954,
    "balance": "732955.66",
    "new_message": 732956,
    "task_count": 732957,
    "country_type": "D50-COUNTRY-TYPE",
    "total": {"posts": 732958, "likes": 732959, "favourites": 732960},
    "apply_designer_status": "D50-DESIGNER-STATUS",
    "is_inner": "D50-IS-INNER",
}


# Keys of the record that other blocks carry for their own records, as in
# 3.0.0-beta.16: a printer's `id` and `create_time`, a cloud job's redacted
# `user_id`. They stay there; every other key is absent from the whole download.
OTHER_RECORDS_KEYS = {"id", "create_time", "user_id"}


def _values(value: Any) -> list[str]:
    """Every scalar inside ``value``, as text."""
    if isinstance(value, dict):
        return [text for item in value.values() for text in _values(item)]
    return [str(value)]


def _absent(dump: str, *keys_and_values: Any) -> None:
    for item in keys_and_values:
        for text in _values(item):
            assert not re.search(rf"(?<![\w.-]){re.escape(text)}(?![\w.-])", dump), text


async def _cloud_download(
    hass: HomeAssistant, cloud: FakeCloud, record: dict[str, Any]
) -> dict[str, Any]:
    cloud.user = record
    entry = await setup_entry(hass, account_entry())
    return await async_get_config_entry_diagnostics(hass, entry)


# -- the record ----------------------------------------------------------------


def test_d50_the_allow_list() -> None:
    assert tuple(KEPT) == ACCOUNT_KEYS


async def test_d50_a_live_shaped_record_keeps_six_keys(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    result = await _cloud_download(hass, cloud, KEPT | DROPPED)
    assert result["cloud"]["account"] == KEPT
    dump = json.dumps(result)
    for key in (*DROPPED, *DROPPED["total"]):
        assert f'"{key}"' not in json.dumps(result["cloud"]), key
        if key not in OTHER_RECORDS_KEYS:
            assert f'"{key}"' not in dump, key
    _absent(dump, *DROPPED.values())
    assert "eyJ" not in dump
    assert REDACTED not in json.dumps(result["cloud"]["account"])


async def test_d50_keys_are_kept_in_the_allow_list_order(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    reversed_record = dict(reversed(list((KEPT | DROPPED).items())))
    result = await _cloud_download(hass, cloud, reversed_record)
    assert list(result["cloud"]["account"]) == list(ACCOUNT_KEYS)


async def test_d50_an_unknown_key_is_absent(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    record = {**cp.user_info(), **KEPT, "real_name": "D50-REAL-NAME-Q7"}
    result = await _cloud_download(hass, cloud, record)
    assert result["cloud"]["account"] == KEPT
    dump = json.dumps(result)
    assert "real_name" not in dump
    assert "D50-REAL-NAME-Q7" not in dump


async def test_d50_a_partial_record(hass: HomeAssistant, cloud: FakeCloud) -> None:
    partial = {"user_status": 1, "login_type": 3, "uploadsize_status": 5}
    result = await _cloud_download(hass, cloud, {**cp.user_info(), **partial})
    assert result["cloud"]["account"] == partial


async def test_d50_an_empty_record(hass: HomeAssistant, cloud: FakeCloud) -> None:
    result = await _cloud_download(hass, cloud, {})
    assert result["cloud"]["account"] == {}


async def test_d50_a_record_without_the_six(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    result = await _cloud_download(hass, cloud, DROPPED)
    assert result["cloud"]["account"] == {}
    _absent(json.dumps(result), *DROPPED.values())


async def test_d50_kept_values_as_the_cloud_gives_them(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Empty, null, nested and text values are kept as they are."""
    kept = {
        "user_status": 0,
        "user_type": None,
        "login_type": "",
        "register_type": [1, 2],
        "register_source": {"app": "android", "store": None},
        "uploadsize_status": False,
    }
    result = await _cloud_download(hass, cloud, {**cp.user_info(), **kept})
    assert result["cloud"]["account"] == kept


async def test_d50_d9_still_applies_to_kept_values(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """A secret-shaped value under a kept key is redacted, by D9's rules."""
    token = cp.jwt(sub="d50-kept-token")
    record = {
        **KEPT,
        "register_source": f"signed in with {token}",
        "user_type": {"session_token": "D50-NESTED-TOKEN", "kind": 2},
        "login_type": f"from {payloads.MAC}",
        "user_status": cp.PRINTER_ID,
    }
    result = await _cloud_download(hass, cloud, record)
    account = result["cloud"]["account"]
    assert account["register_source"] == f"signed in with {REDACTED}"
    assert account["user_type"] == {"session_token": REDACTED, "kind": 2}
    assert account["login_type"] == f"from {REDACTED}"
    assert account["user_status"] == "printer_1"
    dump = json.dumps(result)
    for secret in (token, "D50-NESTED-TOKEN", payloads.MAC, str(cp.PRINTER_ID)):
        assert secret not in dump, secret


async def test_d50_the_user_id_is_absent(hass: HomeAssistant, cloud: FakeCloud) -> None:
    """Before D50 the record's ``id`` was shown, redacted, as ``user_id``."""
    result = await _cloud_download(hass, cloud, {**cp.user_info(), **KEPT})
    account = result["cloud"]["account"]
    assert "user_id" not in account
    assert "id" not in account
    assert not re.search(rf"\b{cp.USER_ID}\b", json.dumps(result))


# -- no record -----------------------------------------------------------------


async def test_d50_no_account_record_is_null(
    hass: HomeAssistant, cloud: FakeCloud
) -> None:
    """Before the first sign-in the account holds no record."""
    entry = await setup_entry(hass, account_entry())
    entry.runtime_data.cloud.account = None
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["cloud"]["account"] is None
    assert result["cloud"]["region"] == "international"


async def test_d50_lan_only_has_no_cloud_block(
    hass: HomeAssistant, printer: MockPrinter
) -> None:
    entry = await setup_entry(hass, lan_entry())
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["cloud"] is None


# -- the rest of the download --------------------------------------------------


async def _cloud_and_lan(
    hass: HomeAssistant, cloud: FakeCloud, printer: MockPrinter
) -> MockConfigEntry:
    """A cloud account with LAN Mode, cloud files and a LAN print that
    charged the ledger."""
    cloud.user = KEPT | DROPPED
    entry = await setup_entry(hass, account_entry(lan=True))
    await entry.runtime_data.cloud.async_fetch_cloud_files()
    printer.client.feed(payloads.ace(payloads.box(0, loaded_slot=0)))
    printer.client.feed(payloads.info(project=payloads.job(supplies_usage=300)))
    await hass.async_block_till_done(wait_background_tasks=True)
    printer.client.feed(payloads.info(project=None))
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def _cloud_only(
    hass: HomeAssistant, cloud: FakeCloud, printer: MockPrinter
) -> MockConfigEntry:
    """A cloud account alone, printing a cloud job, with cloud files."""
    cloud.user = KEPT | DROPPED
    entry = await setup_entry(hass, account_entry())
    await entry.runtime_data.cloud.async_fetch_cloud_files()
    return entry


FIXTURES = {"cloud_and_lan": _cloud_and_lan, "cloud_only": _cloud_only}


@pytest.mark.parametrize("fixture", list(FIXTURES))
async def test_d50_the_rest_of_the_download_is_unchanged(
    hass: HomeAssistant, cloud: FakeCloud, printer: MockPrinter, fixture: str
) -> None:
    entry = await FIXTURES[fixture](hass, cloud, printer)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["cloud"]["account"] == KEPT
    del result["cloud"]["account"]
    expected = json.loads(BETA16_DOWNLOAD.read_text(encoding="utf-8"))[fixture]
    assert json.loads(json.dumps(result)) == expected


def test_d50_the_saved_downloads_fill_every_block() -> None:
    """Between them the two fixtures fill each block the comparison covers."""
    saved = json.loads(BETA16_DOWNLOAD.read_text(encoding="utf-8"))
    both, alone = saved["cloud_and_lan"], saved["cloud_only"]
    for download in (both, alone):
        assert set(download) == {"entry", "cloud", "printers", "ledger", "capabilities"}
        assert set(download["cloud"]) == {
            "region",
            "auth_mode",
            "last_poll_ok",
            "mqtt",
            "cloud_files",
        }
        assert download["cloud"]["cloud_files"]
        assert download["printers"][0]["cloud"]["detail"]
    assert both["printers"][0]["printer"]["state"]["ace_boxes"]
    assert both["printers"][0]["connection"]["discovery"]
    assert both["ledger"]["jobs"]
    assert both["capabilities"]["printers"]
    assert alone["printers"][0]["cloud"]["job"]
    assert alone["printers"][0]["cloud"]["job_detail"]


def test_d50_the_saved_downloads_have_no_account_value() -> None:
    """The recorded beta-16 downloads carry none of the record's values."""
    text = BETA16_DOWNLOAD.read_text(encoding="utf-8")
    assert '"account"' not in text
    assert {key for key in DROPPED if f'"{key}"' in text} == OTHER_RECORDS_KEYS
    _absent(text, *DROPPED.values(), KEPT["register_source"])
