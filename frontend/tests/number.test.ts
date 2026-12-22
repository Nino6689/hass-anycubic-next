// Beta 14, D47: numbers in the user's number format.

import { describe, expect, it } from "vitest";
import { AnycubicCard } from "../src/card/card";
import { AnycubicDrying } from "../src/card/dialogs";
import type { HomeAssistant } from "../src/ha/types";
import { Printer } from "../src/lib/entities";
import {
  formatDuration,
  formatGrams,
  formatMoney,
  formatPercent,
  formatProgress,
  formatTemperature,
} from "../src/lib/format";
import {
  formatCurrency,
  formatGiven,
  formatLeadingNumber,
  formatNumber,
  localesFor,
  numberLocale,
} from "../src/lib/number";
import { dryingProgressText } from "../src/panel/main-page";
import { device, hassWith } from "./fixtures";

/** Home Assistant's `hass` for a language and, when given, a number format. */
function hassFor(language: string, number_format?: string, withLocale = true) {
  const h = hassWith(
    [device("p1", { name: "Kobra" })],
    [
      { id: "sensor.kobra_job_state", device: "p1", key: "job_state", state: "printing" },
      { id: "binary_sensor.kobra_online", device: "p1", key: "printer_online", state: "on" },
      { id: "sensor.kobra_status", device: "p1", key: "current_status", state: "busy", attrs: { material_type: "Filament" } },
      { id: "sensor.kobra_nozzle", device: "p1", key: "curr_nozzle_temp", state: "25", attrs: { unit_of_measurement: "°C" } },
      { id: "sensor.kobra_bed", device: "p1", key: "curr_hotbed_temp", state: "60.456", attrs: { unit_of_measurement: "°C" } },
      { id: "sensor.kobra_progress", device: "p1", key: "job_progress", state: "45.5" },
      { id: "sensor.kobra_layer", device: "p1", key: "job_current_layer", state: "1234" },
      { id: "sensor.kobra_layers", device: "p1", key: "job_total_layers", state: "2000" },
      { id: "sensor.kobra_fan", device: "p1", key: "fan_speed_pct", state: "50" },
      { id: "sensor.kobra_height", device: "p1", key: "job_model_height", state: "12.05" },
      { id: "sensor.kobra_name", device: "p1", key: "job_name", state: "1234.5" },
      { id: "sensor.kobra_dry_left", device: "p1", key: "dry_status_remaining_time", state: "90" },
      { id: "sensor.kobra_dry_total", device: "p1", key: "dry_status_total_duration", state: "360" },
      { id: "sensor.kobra_cost", device: "p1", key: "job_cost", state: "1234.5" },
      { id: "sensor.kobra_need", device: "p1", key: "job_filament_required", state: "1234.4" },
      { id: "sensor.kobra_wear", device: "p1", key: "nozzle_wear_percent", state: "12.34" },
      {
        id: "select.kobra_axis_step",
        device: "p1",
        key: "axis_step",
        state: "0.1 mm",
        attrs: { options: ["0.1 mm", "1 mm", "15 mm", "1500 mm"] },
      },
      {
        id: "button.kobra_dry_1",
        device: "p1",
        key: "drying_start_preset_1",
        state: "unknown",
        attrs: { duration: 240, temperature: 45.5 },
        platform: "anycubic_cloud",
      },
    ],
  );
  return {
    ...h,
    language,
    ...(withLocale ? { locale: number_format === undefined ? { language } : { language, number_format } } : {}),
    config: {},
  } as unknown as HomeAssistant;
}

/** The text a lit template would render, tags removed. */
function text(v: unknown): string {
  if (v === null || v === undefined || typeof v === "symbol" || typeof v === "function") return "";
  if (Array.isArray(v)) return v.map(text).join("");
  if (typeof v === "object" && "strings" in v && "values" in v) {
    const t = v as { strings: readonly string[]; values: unknown[] };
    return t.strings.reduce((out, s, i) => out + s + (i < t.values.length ? text(t.values[i]) : ""), "");
  }
  return String(v);
}
const visible = (v: unknown) =>
  text(v)
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

type CardInternals = {
  hass?: HomeAssistant;
  setConfig(c: Record<string, unknown>): void;
  willUpdate(changed: Map<string, unknown>): void;
  statValue(stat: string): unknown;
  renderProgress(): unknown;
  renderInsights(): unknown;
  renderMovePad(): unknown;
};

/** The step chips of a rendered move pad: their label and click handler. */
function chips(v: unknown, out: { label: string; click: () => unknown }[] = []) {
  if (Array.isArray(v)) v.forEach((x) => chips(x, out));
  else if (v && typeof v === "object" && "strings" in v && "values" in v) {
    const t = v as { strings: readonly string[]; values: unknown[] };
    if (t.strings.join("").includes('class="chip')) {
      const click = t.values.find((x) => typeof x === "function") as () => unknown;
      out.push({ label: visible(t.values[t.values.length - 1]), click });
    } else t.values.forEach((x) => chips(x, out));
  }
  return out;
}

function card(hass: HomeAssistant, config: Record<string, unknown> = {}) {
  const c = new AnycubicCard() as unknown as CardInternals;
  c.hass = hass;
  c.setConfig({ printer_id: "p1", round: false, ...config });
  c.willUpdate(new Map<string, unknown>([["raw", undefined], ["hass", undefined]]));
  return {
    stat: (s: string) => visible(c.statValue(s)),
    progress: () => visible(c.renderProgress()),
    insights: () => visible(c.renderInsights()),
    chips: () => chips(c.renderMovePad()),
  };
}

describe("the nozzle on the card (D47)", () => {
  it("shows 25,00°C in German and 25.00°C in English", () => {
    expect(card(hassFor("de")).stat("Hotend")).toBe("25,00°C");
    expect(card(hassFor("en")).stat("Hotend")).toBe("25.00°C");
    expect(card(hassFor("fr")).stat("Hotend")).toBe("25,00°C");
    expect(card(hassFor("zh-Hans")).stat("Hotend")).toBe("25.00°C");
    expect(card(hassFor("de")).stat("Bed")).toBe("60,46°C");
  });
  it("shows 25°C with round, in every language", () => {
    for (const lang of ["de", "en", "fr", "zh-Hans"]) expect(card(hassFor(lang), { round: true }).stat("Hotend")).toBe("25°C");
  });
  it("follows the profile's number format over the language", () => {
    expect(card(hassFor("de", "comma_decimal")).stat("Hotend")).toBe("25.00°C");
    expect(card(hassFor("en", "decimal_comma")).stat("Hotend")).toBe("25,00°C");
    expect(card(hassFor("de", "language")).stat("Hotend")).toBe("25,00°C");
  });
  it("follows the language when locale or its number_format is missing (older Home Assistant)", () => {
    expect(card(hassFor("de", undefined, false)).stat("Hotend")).toBe("25,00°C");
    expect(card(hassFor("de")).stat("Hotend")).toBe("25,00°C");
    expect(card(hassFor("en", undefined, false)).stat("Hotend")).toBe("25.00°C");
  });
  it("converts to °F as before", () => {
    expect(card(hassFor("de"), { temperatureUnit: "F" }).stat("Hotend")).toBe("77,00°F");
  });
});

describe("each number_format setting, for 1234.5", () => {
  const cases: [string, string, string][] = [
    ["language", "de", "1.234,5"],
    ["language", "en", "1,234.5"],
    ["language", "fr", "1\u202f234,5"],
    ["language", "zh-Hans", "1,234.5"],
    ["comma_decimal", "de", "1,234.5"],
    ["decimal_comma", "en", "1.234,5"],
    ["space_comma", "en", "1\u202f234,5"],
    ["none", "de", "1234.5"],
    ["none", "en", "1234.5"],
  ];
  for (const [setting, language, want] of cases) {
    it(`${setting} (${language}) writes ${want}`, () => {
      expect(formatNumber(1234.5, { language, number_format: setting }, 1)).toBe(want);
    });
  }
  it("space_comma separates thousands with a space and decimals with a comma", () => {
    expect(formatNumber(1234.5, { language: "en", number_format: "space_comma" }, 1)).toMatch(/^1\s234,5$/);
  });
  it("quote_decimal writes Swiss German's apostrophe and a point", () => {
    // CLDR has used both ’ and ' for de-CH; either is the setting's "1'234.5".
    expect(formatNumber(1234.5, { language: "en", number_format: "quote_decimal" }, 1)).toMatch(/^1['’]234\.5$/);
  });
  it("system follows the browser's own locale", () => {
    const browser = new Intl.NumberFormat(undefined, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(1234.5);
    expect(formatNumber(1234.5, { language: "de", number_format: "system" }, 1)).toBe(browser);
    expect(localesFor({ language: "de", number_format: "system" })).toBeUndefined();
  });
  it("a missing locale, a missing setting or an unknown one follow the language", () => {
    expect(formatNumber(1234.5, "de", 1)).toBe("1.234,5");
    expect(formatNumber(1234.5, { language: "de" }, 1)).toBe("1.234,5");
    expect(formatNumber(1234.5, { language: "de", number_format: "some_future_value" }, 1)).toBe("1.234,5");
    expect(formatNumber(1234.5, undefined, 1)).toBe("1,234.5");
    expect(numberLocale({ language: "de" })).toEqual({ language: "de", number_format: undefined });
    expect(numberLocale({ language: "en", locale: { language: "de", number_format: "none" } })).toEqual({
      language: "de",
      number_format: "none",
    });
    expect(numberLocale(undefined)).toEqual({ language: undefined, number_format: undefined });
  });
  it("a language Intl refuses falls back to English", () => {
    expect(formatNumber(1234.5, "not a language!", 1)).toBe("1,234.5");
  });
});

describe("decimals and rounding are unchanged", () => {
  it("rounds exactly as toFixed did, for every number of decimals the card shows", () => {
    const values = [0, 0.005, 0.015, 1.005, 2.5, -2.5, 12.345, 99.995, 215.456, 33.3333, -17.775, 1e-7, 1234.5678];
    for (let i = 0; i < 200; i++) values.push(Math.round(Math.sin(i) * 1e6) / 1e3);
    for (const v of values) {
      for (const d of [0, 1, 2]) {
        const before = v.toFixed(d);
        const now = formatNumber(v, { number_format: "none" }, d);
        expect(now, `${v} with ${d}`).toBe(/^-0(\.0+)?$/.test(before) ? before.slice(1) : before);
      }
    }
  });
  it("keeps the round option's Math.round", () => {
    expect(formatTemperature(-2.5, "°C", "C", true, "de")).toBe("-2°C");
    expect(formatTemperature(215.5, "°C", "C", true, "de")).toBe("216°C");
  });
  it("never writes a negative zero", () => {
    expect(formatNumber(-0.001, "de", 2)).toBe("0,00");
    expect(formatTemperature(-0.4, "°C", "C", true, "en")).toBe("0°C");
  });
  it("keeps the decimals a state was written with", () => {
    expect(formatGiven("0.05", "de")).toBe("0,05");
    expect(formatGiven("12.50", "de")).toBe("12,50");
    expect(formatGiven("1234", "de")).toBe("1.234");
    expect(formatGiven("190", "fr")).toBe("190");
    expect(formatGiven(45.5, "de")).toBe("45,5");
    expect(formatGiven("abc", "de")).toBe("abc");
    expect(formatGiven("1e3", "de")).toBe("1e3");
  });
});

describe("percentages, money and grams (D47)", () => {
  it("a percentage in German uses a comma", () => {
    expect(formatPercent(12.34, 1, "de")).toBe("12,3%");
    expect(formatPercent(12.34, 1, "en")).toBe("12.3%");
    expect(formatPercent(25, 2, "fr")).toBe("25,00%");
  });
  it("a cost without a currency in German uses a comma", () => {
    expect(formatMoney(3.5, "de", undefined)).toBe("3,50");
    expect(formatMoney(1234.5, "de", undefined)).toBe("1.234,50");
    expect(formatMoney(1234.5, "en", undefined)).toBe("1,234.50");
    expect(formatMoney(3.5, { language: "en", number_format: "decimal_comma" }, undefined)).toBe("3,50");
  });
  it("a cost with a currency keeps Intl's currency format, with the same separator choice", () => {
    expect(formatMoney(3.5, "de", "EUR")).toBe("3,50\u00a0€");
    expect(formatMoney(3.5, "en", "EUR")).toBe("€3.50");
    expect(formatMoney(1234.5, { language: "de", number_format: "comma_decimal" }, "EUR")).toBe("€1,234.50");
    expect(formatMoney(1234.5, { language: "de", number_format: "none" }, "EUR")).toBe("€1234.50");
    expect(formatCurrency(1234.5, { language: "de", number_format: "decimal_comma" }, "EUR")).toBe("1.234,50\u00a0€");
    expect(formatMoney(3.5, "de", "NOT A CODE")).toBe("3,50 NOT A CODE");
  });
  it("grams group thousands as the setting says", () => {
    expect(formatGrams(1234.4, "de")).toBe("1.234 g");
    expect(formatGrams(1234.4, "en")).toBe("1,234 g");
    expect(formatGrams(1234.4, { language: "de", number_format: "none" })).toBe("1234 g");
  });
  it("the progress beside the bar", () => {
    expect(formatProgress(45.5, false, "de")).toBe("45,5%");
    expect(formatProgress(33.3333, false, "de")).toBe("33,33%");
    expect(formatProgress(12, false, "de")).toBe("12%");
    expect(formatProgress(45.5, true, "de")).toBe("46%");
    expect(formatProgress(45.5, false, "en")).toBe("45.5%");
  });
  it("durations keep their form", () => {
    expect(formatDuration(5 * 3600 + 3 * 60, false, "de")).toBe("5h 3m");
    expect(formatDuration(1234 * 86400, true, "de")).toBe("1.234d");
  });
});

describe("the card and the panel write numbers in the user's format (D47)", () => {
  it("progress and layers", () => {
    expect(card(hassFor("de")).progress()).toContain("45,5%");
    expect(card(hassFor("de")).progress()).toContain("1.234");
    expect(card(hassFor("de")).progress()).toContain("2.000");
    expect(card(hassFor("en")).progress()).toContain("45.5%");
    expect(card(hassFor("de"), { round: true }).progress()).toContain("46%");
  });
  it("stats from numeric states, and text states left alone", () => {
    const de = card(hassFor("de"));
    expect(de.stat("Layer")).toBe("1.234");
    expect(de.stat("Fan Speed")).toBe("50%");
    expect(de.stat("Model Height")).toBe("12,05 mm");
    expect(de.stat("Dry Time")).toContain("90 min");
    expect(de.stat("Project")).toBe("1234.5");
    expect(card(hassFor("en")).stat("Model Height")).toBe("12.05 mm");
  });
  it("insights: cost, grams and nozzle wear", () => {
    const de = card(hassFor("de")).insights();
    expect(de).toContain("1.234,50");
    expect(de).toContain("1.234 g");
    expect(de).toContain("12,3%");
    const en = card(hassFor("en")).insights();
    expect(en).toContain("1,234.50");
    expect(en).toContain("12.3%");
  });
  it("the move pad's step chips show the number format and send the option unchanged (B14-A1)", async () => {
    expect(card(hassFor("de")).chips().map((c) => c.label)).toEqual(["0,1 mm", "1 mm", "15 mm", "1.500 mm"]);
    expect(card(hassFor("en")).chips().map((c) => c.label)).toEqual(["0.1 mm", "1 mm", "15 mm", "1,500 mm"]);
    for (const lang of ["de", "en"]) {
      const hass = hassFor(lang);
      const calls: unknown[][] = [];
      hass.callService = async (...args: unknown[]) => {
        calls.push(args);
      };
      const pad = card(hass).chips();
      for (const chip of pad) await chip.click();
      expect(calls).toEqual(
        ["0.1 mm", "1 mm", "15 mm", "1500 mm"].map((option) => [
          "select",
          "select_option",
          { entity_id: "select.kobra_axis_step", option },
        ]),
      );
    }
  });
  it("a label that starts with a number", () => {
    expect(formatLeadingNumber("0.1 mm", "de")).toBe("0,1 mm");
    expect(formatLeadingNumber("12.50", "de")).toBe("12,50");
    expect(formatLeadingNumber("Standard", "de")).toBe("Standard");
    expect(formatLeadingNumber("0.1mm", "de")).toBe("0.1mm");
    expect(formatLeadingNumber("Mode 2", "de")).toBe("Mode 2");
  });
  it("the drying presets in the card's dialog", () => {
    const hass = hassFor("de");
    const d = new AnycubicDrying() as unknown as { hass: HomeAssistant; printer: Printer; render(): unknown };
    d.hass = hass;
    d.printer = new Printer(hass, "p1");
    expect(visible(d.render())).toContain("240 min @ 45,5°C");
    d.hass = hassFor("en");
    expect(visible(d.render())).toContain("240 min @ 45.5°C");
  });
  it("the panel's drying progress", () => {
    expect(dryingProgressText(90, 360, "de")).toBe("1h 30m (25,00%)");
    expect(dryingProgressText(90, 360, "en")).toBe("1h 30m (25.00%)");
    expect(dryingProgressText(100, 300, { language: "en", number_format: "decimal_comma" })).toBe("1h 40m (33,33%)");
    expect(dryingProgressText(0, 300, "de")).toBeUndefined();
    expect(dryingProgressText(undefined, 300, "de")).toBeUndefined();
  });
});

// Vite's glob import (vitest runs through Vite): every source file as text.
declare global {
  interface ImportMeta {
    glob(pattern: string, options: { query: "?raw"; import: "default"; eager: true }): Record<string, string>;
  }
}
const SOURCES = import.meta.glob("../src/**/*.ts", { query: "?raw", import: "default", eager: true });

describe("one formatter (D47)", () => {
  it("no toFixed, toPrecision, toLocaleString or Intl.NumberFormat outside src/lib/number.ts", () => {
    const found: string[] = [];
    for (const [path, source] of Object.entries(SOURCES)) {
      if (path === "../src/lib/number.ts") continue;
      source.split("\n").forEach((line, i) => {
        if (/\.(toFixed|toPrecision|toLocaleString)\s*\(|Intl\s*\.\s*NumberFormat/.test(line)) found.push(`${path}:${i + 1}`);
      });
    }
    expect(found).toEqual([]);
  });
  it("the scan reads every source file, the formatter included", () => {
    expect(Object.keys(SOURCES)).toContain("../src/card/card.ts");
    expect(Object.keys(SOURCES)).toContain("../src/panel/main-page.ts");
    expect(Object.keys(SOURCES).length).toBeGreaterThan(20);
    expect(SOURCES["../src/lib/number.ts"]).toMatch(/\.toFixed\(/);
  });
});
