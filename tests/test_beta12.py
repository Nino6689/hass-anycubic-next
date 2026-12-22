"""Beta 12 (D45): the integration in German, Spanish, French, Dutch and Chinese."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator, Mapping
import json
from pathlib import Path
import re
import string
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.generated.languages import LANGUAGES as HA_LANGUAGES
from homeassistant.helpers import (
    entity_registry as er,
    issue_registry as ir,
    translation,
)
from homeassistant.util import slugify
import pytest

from custom_components.anycubic_cloud.const import DOMAIN

from . import payloads
from .conftest import MockPrinter, cloud_entry, lan_entry, setup_entry

TRANSLATIONS = (
    Path(__file__).parent.parent / "custom_components" / DOMAIN / "translations"
)
LANGUAGES = ("de", "es", "fr", "nl", "zh-Hans")
P = "anycubic_kobra_s1"


def _leaves(node: Mapping[str, Any], path: str = "") -> Iterator[tuple[str, Any]]:
    for key, value in node.items():
        if isinstance(value, Mapping):
            yield from _leaves(value, f"{path}{key}.")
        else:
            yield f"{path}{key}", value


def _strings(language: str) -> dict[str, Any]:
    return dict(_leaves(json.loads((TRANSLATIONS / f"{language}.json").read_text())))


def _placeholders(text: str) -> Counter[str]:
    return Counter(
        field for _, field, _, _ in string.Formatter().parse(text) if field is not None
    )


def key_differences(
    english: Mapping[str, Any], other: Mapping[str, Any]
) -> tuple[set[str], set[str]]:
    """Keys missing from ``other``, and keys only ``other`` has."""
    return set(english) - set(other), set(other) - set(english)


ENGLISH = _strings("en")


def test_d45_the_languages_shipped() -> None:
    """en plus the five D45 languages, under codes Home Assistant knows."""
    shipped = {path.stem for path in TRANSLATIONS.glob("*.json")}
    assert shipped == {"en", *LANGUAGES}
    assert shipped <= set(HA_LANGUAGES)


@pytest.mark.parametrize("language", LANGUAGES)
def test_d45_exactly_the_english_keys(language: str) -> None:
    missing, extra = key_differences(ENGLISH, _strings(language))
    assert not missing, f"{language} lacks {sorted(missing)}"
    assert not extra, f"{language} has keys en.json does not: {sorted(extra)}"


def test_d45_a_key_added_to_english_only_is_caught() -> None:
    """What the test above does when en.json gains a string: it fails."""
    english = dict(ENGLISH) | {"entity.sensor.new_sensor.name": "New sensor"}
    for language in LANGUAGES:
        missing, extra = key_differences(english, _strings(language))
        assert missing == {"entity.sensor.new_sensor.name"}
        assert not extra


@pytest.mark.parametrize("language", LANGUAGES)
def test_d45_placeholders_match_english(language: str) -> None:
    for key, text in _strings(language).items():
        assert isinstance(text, str), key
        assert _placeholders(text) == _placeholders(ENGLISH[key]), key


@pytest.mark.parametrize("language", LANGUAGES)
def test_d45_links_names_and_units_kept(language: str) -> None:
    """Markdown link targets, URLs, product names and units stay as in English."""
    kept = (
        "Anycubic",
        "Slicer Next",
        "Kobra 2",
        "ACE",
        "LAN Mode",
        "MQTT",
        "Home Assistant",
        "YAML",
        "anycubic.com",
        "anycubicloud.com",
        "192.168.1.50",
        "°C",
        "kWh",
        "MWh",
        "kg",
        "%",
    )
    for key, text in _strings(language).items():
        english = ENGLISH[key]
        targets = re.findall(r"\]\(([^)]*)\)", english)
        assert re.findall(r"\]\(([^)]*)\)", text) == targets, key
        assert len(re.findall(r"\[[^\]]*\]\(", text)) == len(targets), key
        for word in kept:
            assert english.count(word) <= text.count(word), (key, word)


@pytest.mark.parametrize("language", ["en", *LANGUAGES])
def test_d45_values_follow_hassfests_rules(language: str) -> None:
    """The value rules of Home Assistant's translation schema (hassfest), for
    every language; CI also runs hassfest's own schema over each file."""
    for key, text in _strings(language).items():
        assert text == text.strip(), key
        assert not re.search(r"<[a-zA-Z/!]", text), key
        assert not re.search(r"'\{[^{}]*\}'", text), key
        assert all(name.isidentifier() for name in _placeholders(text)), key
        assert "[%key:" not in text, key
        assert "  " not in text, key


@pytest.mark.parametrize("language", ["en", *LANGUAGES])
def test_d45_entity_names_are_distinct(language: str) -> None:
    """New entity ids are made from the names (in de, es, fr and nl too), so two
    entities of one platform never share a name."""
    entities = json.loads((TRANSLATIONS / f"{language}.json").read_text())["entity"]
    for platform, names in entities.items():
        slugs = Counter(slugify(entity["name"]) for entity in names.values())
        assert not [slug for slug, count in slugs.items() if count > 1], platform


async def test_d45_german_install(hass: HomeAssistant, printer: MockPrinter) -> None:
    """With Home Assistant in German: entity names, a config-flow step, a repair
    and an error come out in German; an existing entity keeps its id."""
    hass.config.language = "de"
    entry = lan_entry()
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    existing = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{payloads.MAC_UID}-curr_nozzle_temp",
        config_entry=entry,
        suggested_object_id=f"{P}_nozzle_temperature",
    )
    await setup_entry(hass, entry)

    # An entity from before the update keeps its id; its name is German.
    assert existing.entity_id == f"sensor.{P}_nozzle_temperature"
    nozzle = hass.states.get(existing.entity_id)
    assert nozzle is not None
    assert nozzle.attributes["friendly_name"] == "Anycubic Kobra S1 Düsentemperatur"
    # A new entity gets a German name, and (D45's fact) an id made from it.
    light = registry.async_get_entity_id(
        "light", DOMAIN, f"{payloads.MAC_UID}-printer_light"
    )
    assert light == f"light.{P}_druckerbeleuchtung"
    state = hass.states.get(light)
    assert state is not None
    assert state.attributes["friendly_name"] == "Anycubic Kobra S1 Druckerbeleuchtung"
    assert (
        registry.async_get_entity_id("sensor", DOMAIN, f"{payloads.MAC_UID}-job_state")
        == f"sensor.{P}_auftragsstatus"
    )

    # The config flow's first step, as the frontend shows it.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["step_id"] == "user"
    config = await translation.async_get_translations(hass, "de", "config", [DOMAIN])
    prefix = f"component.{DOMAIN}.config.step.user"
    assert config[f"{prefix}.title"] == "Wie soll Home Assistant den Drucker erreichen?"
    assert config[f"{prefix}.menu_options.cloud"] == "Über mein Anycubic-Konto"
    hass.config_entries.flow.async_abort(result["flow_id"])

    # A repair: a cloud entry without the app credentials raises one.
    await setup_entry(hass, cloud_entry(lan=False))
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "cloud_credentials_unavailable")
    assert issue is not None
    issues = await translation.async_get_translations(hass, "de", "issues", [DOMAIN])
    title = issues[f"component.{DOMAIN}.issues.{issue.translation_key}.title"]
    assert title == "Anycubic-Cloud-Funktionen sind nicht verfügbar"

    # An error: a cloud-only action on a LAN printer.
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "print_local_file",
            {
                "config_entry": entry.entry_id,
                "printer_id": payloads.PRINTER_ID,
                "filename": "cube.gcode",
            },
            blocking=True,
        )
    errors = await translation.async_get_translations(
        hass, "de", "exceptions", [DOMAIN]
    )
    key = f"component.{DOMAIN}.exceptions.{err.value.translation_key}.message"
    message = errors[key]
    assert message.format(**(err.value.translation_placeholders or {})) == (
        "Die Aktion print_local_file braucht die Anycubic-Cloud, die ein Drucker "
        "im LAN Mode nicht nutzen kann."
    )
