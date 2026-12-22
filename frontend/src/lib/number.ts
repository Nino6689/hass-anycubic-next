// Numbers in the user's number format (Beta 14, D47). This is the one place the
// card and the panel turn a number into text: every number they write out goes
// through `formatNumber` (or a helper built on it), following the "Number
// format" setting of the user's Home Assistant profile.
//
// `toFixed`, `toLocaleString` and `Intl.NumberFormat` are used here and nowhere
// else in `src/` (an ESLint rule and `tests/number.test.ts` keep it so).

import type { HomeAssistant } from "../ha/types";

/** The values of Home Assistant's profile setting `locale.number_format`. */
export type NumberFormatSetting =
  | "language"
  | "system"
  | "comma_decimal"
  | "decimal_comma"
  | "space_comma"
  | "quote_decimal"
  | "none";

/** The two fields of `hass.locale` that decide how a number is written. */
export interface NumberLocale {
  language?: string;
  number_format?: NumberFormatSetting | string;
}

/** A number locale, or a bare language code meaning "follow that language". */
export type NumberLocaleInput = NumberLocale | string | undefined;

/** The number locale of a `hass` object: its profile setting, else its display language. */
export function numberLocale(hass: Pick<HomeAssistant, "language" | "locale"> | undefined): NumberLocale {
  return {
    language: hass?.locale?.language || hass?.language || undefined,
    number_format: hass?.locale?.number_format,
  };
}

function normalise(input: NumberLocaleInput): NumberLocale {
  return typeof input === "string" ? { language: input } : (input ?? {});
}

/**
 * The Intl locales a setting stands for. `undefined` is the browser's own
 * locale ("system"). "language", a missing setting and any value this card
 * does not know follow the display language.
 */
export function localesFor(input: NumberLocaleInput): string | string[] | undefined {
  const loc = normalise(input);
  switch (loc.number_format) {
    case "system":
      return undefined;
    case "comma_decimal":
      return ["en-US", "en"]; // 1,234.5
    case "decimal_comma":
      return ["de", "es", "it"]; // 1.234,5
    case "space_comma":
      return ["fr", "sv", "cs"]; // 1 234,5
    case "quote_decimal":
      return ["de-CH"]; // 1’234.5
    case "none":
      return ["en-US", "en"]; // 1234.5, without grouping (below)
    default:
      return loc.language || "en";
  }
}

const cache = new Map<string, Intl.NumberFormat>();

/** A cached Intl formatter; a locale Intl refuses falls back to English. */
function formatter(input: NumberLocaleInput, options: Intl.NumberFormatOptions): Intl.NumberFormat {
  const loc = normalise(input);
  const locales = localesFor(loc);
  const opts: Intl.NumberFormatOptions = loc.number_format === "none" ? { ...options, useGrouping: false } : options;
  const key = JSON.stringify([locales ?? null, opts]);
  let f = cache.get(key);
  if (!f) {
    try {
      f = new Intl.NumberFormat(locales, opts);
    } catch {
      f = new Intl.NumberFormat("en", opts);
    }
    cache.set(key, f);
  }
  return f;
}

/**
 * Write a number in the user's format. It is rounded exactly as
 * `value.toFixed(maxDecimals)` rounds, then shown with at least `minDecimals`
 * (default: all `maxDecimals`) and at most `maxDecimals` decimals, with the
 * setting's decimal mark and grouping. Negative zero is written as zero.
 */
export function formatNumber(value: number, locale: NumberLocaleInput, maxDecimals = 0, minDecimals = maxDecimals): string {
  if (!Number.isFinite(value)) return String(value);
  const max = Math.min(20, Math.max(0, Math.trunc(maxDecimals)));
  const min = Math.min(max, Math.max(0, Math.trunc(minDecimals)));
  const rounded = Number(value.toFixed(max)) || 0; // same rounding as before; -0 becomes 0
  return formatter(locale, { minimumFractionDigits: min, maximumFractionDigits: max }).format(rounded);
}

/** Decimals written in a plain decimal number, `"0.05"` → 2; undefined when it is not one. */
function writtenDecimals(text: string): number | undefined {
  const m = /^[-+]?\d+(?:\.(\d+))?$/.exec(text.trim());
  return m ? (m[1]?.length ?? 0) : undefined;
}

/**
 * A number exactly as given (an entity's state, an attribute), with the
 * decimals it was written with, in the user's format: `"0.05"` → `0,05` in
 * German. Text that is not a plain decimal number is returned unchanged.
 */
export function formatGiven(value: string | number, locale: NumberLocaleInput): string {
  const text = String(value);
  const decimals = writtenDecimals(text);
  if (decimals === undefined || decimals > 20) return text;
  return formatNumber(Number(text), locale, decimals);
}

/**
 * A label that starts with a number, such as a select option `"0.1 mm"`: the
 * number in the user's format, the rest as it is (`0,1 mm` in German). A
 * label that does not start with a plain decimal number is returned unchanged.
 * Only for showing: the option itself is what is sent back.
 */
export function formatLeadingNumber(label: string, locale: NumberLocaleInput): string {
  const m = /^([-+]?\d+(?:\.\d+)?)(?=$|\s)(.*)$/s.exec(label);
  return m ? `${formatGiven(m[1], locale)}${m[2]}` : label;
}

/**
 * An amount of money. With a currency, Intl's currency format in the locale
 * the setting chooses; without one, two decimals; with a code Intl refuses,
 * two decimals and the code.
 */
export function formatCurrency(value: number, locale: NumberLocaleInput, currency: string | undefined): string {
  if (!currency) return formatNumber(value, locale, 2);
  try {
    // A code Intl refuses throws here, in the chosen locale and in English alike.
    return formatter(locale, { style: "currency", currency }).format(value || 0);
  } catch {
    return `${formatNumber(value, locale, 2)} ${currency}`;
  }
}
