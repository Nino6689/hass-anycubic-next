// D46: the card and panel in de, es, fr, nl and zh-Hans, kept in step with
// en.json (FRONTEND.md §5).

import { describe, expect, it } from "vitest";
import { ALL_STATS } from "../src/lib/config";
import { confirmMessage, LANGUAGES, localize, type ConfirmVerb } from "../src/localize";
import english from "../src/localize/languages/en.json";

type Tree = { [key: string]: string | Tree };

const en = english as Tree;
const OTHERS = ["de", "es", "fr", "nl", "zh-Hans"] as const;
const VERBS: ConfirmVerb[] = ["pause", "resume", "cancel"];

/** Every string as dotted key -> text. */
function strings(tree: Tree, prefix = "", out = new Map<string, string>()): Map<string, string> {
  for (const [k, v] of Object.entries(tree)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (typeof v === "string") out.set(key, v);
    else strings(v, key, out);
  }
  return out;
}

/** Every object's dotted path, empty ones included ("panels.debug.cards"). */
function objects(tree: Tree, prefix = "", out: string[] = []): string[] {
  for (const [k, v] of Object.entries(tree)) {
    if (typeof v === "string") continue;
    const key = prefix ? `${prefix}.${k}` : k;
    out.push(key);
    objects(v, key, out);
  }
  return out;
}

/** What a language lacks or has extra, against English. */
function keyProblems(base: Tree, other: Tree): string[] {
  const a = strings(base);
  const b = strings(other);
  const problems: string[] = [];
  for (const k of a.keys()) if (!b.has(k)) problems.push(`missing ${k}`);
  for (const k of b.keys()) if (!a.has(k)) problems.push(`extra ${k}`);
  const oa = new Set(objects(base));
  const ob = new Set(objects(other));
  for (const k of oa) if (!ob.has(k)) problems.push(`missing object ${k}`);
  for (const k of ob) if (!oa.has(k)) problems.push(`extra object ${k}`);
  return problems;
}

/** The `{name}` placeholders of a string, sorted, repeats kept. */
function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
}

/** Strings whose placeholders differ from their English string's. */
function placeholderProblems(base: Tree, other: Tree): string[] {
  const b = strings(other);
  const problems: string[] = [];
  for (const [k, text] of strings(base)) {
    const theirs = b.get(k);
    if (theirs === undefined) continue;
    if (placeholders(theirs).join(",") !== placeholders(text).join(",")) problems.push(k);
  }
  return problems;
}

function count(text: string, word: string): number {
  return text.split(word).length - 1;
}

describe("D46: every language has en.json's keys and placeholders", () => {
  it("ships English and the five languages", () => {
    expect(Object.keys(LANGUAGES)).toEqual(["en", ...OTHERS]);
    expect(strings(en).size).toBe(233);
  });

  it.each(OTHERS)("%s has exactly en.json's keys", (lang) => {
    expect(keyProblems(en, LANGUAGES[lang])).toEqual([]);
    expect(objects(LANGUAGES[lang])).toEqual(objects(en));
  });

  it.each(OTHERS)("%s keeps each string's placeholders", (lang) => {
    expect(placeholderProblems(en, LANGUAGES[lang])).toEqual([]);
    for (const [k, text] of strings(LANGUAGES[lang])) {
      expect(text.trim(), k).not.toBe("");
      expect(text, k).toBe(text.trim());
    }
  });

  it("catches a key added to en.json alone, and a changed placeholder", () => {
    const grown = structuredClone(en);
    (grown.card as Tree).new_label = "New label";
    (grown.card as Tree).print_settings = {
      ...((grown.card as Tree).print_settings as Tree),
      confirm_message: "Do you want to {action} the {job}?",
    };
    for (const lang of OTHERS) {
      expect(keyProblems(grown, LANGUAGES[lang])).toEqual(["missing card.new_label"]);
      expect(placeholderProblems(grown, LANGUAGES[lang])).toEqual(["card.print_settings.confirm_message"]);
    }
  });

  it.each(OTHERS)("%s leaves no sentence in English", (lang) => {
    const theirs = strings(LANGUAGES[lang]);
    const same = [...strings(en)].filter(([k, text]) => text.length >= 12 && theirs.get(k) === text).map(([k]) => k);
    expect(same).toEqual([]);
  });
});

describe("D46: the stat rows", () => {
  it.each(OTHERS)("%s keeps the monitored_stats keys, spaces included", (lang) => {
    const ours = (en.card as Tree).monitored_stats as Tree;
    const theirs = (LANGUAGES[lang].card as Tree).monitored_stats as Tree;
    expect(Object.keys(theirs)).toEqual(Object.keys(ours));
    for (const s of ALL_STATS) expect(typeof theirs[s], s).toBe("string");
    expect(theirs["T Hotend"]).not.toBe(ours["T Hotend"]);
  });
});

describe("D46: the confirmation sentence", () => {
  const expected: Record<string, Record<ConfirmVerb, string>> = {
    en: {
      pause: "Do you want to pause the print?",
      resume: "Do you want to resume the print?",
      cancel: "Do you want to cancel the print?",
    },
    de: {
      pause: "Möchtest du den Druck pausieren?",
      resume: "Möchtest du den Druck fortsetzen?",
      cancel: "Möchtest du den Druck abbrechen?",
    },
    es: {
      pause: "¿Quieres pausar la impresión?",
      resume: "¿Quieres reanudar la impresión?",
      cancel: "¿Quieres cancelar la impresión?",
    },
    fr: {
      pause: "Voulez-vous mettre en pause l'impression ?",
      resume: "Voulez-vous reprendre l'impression ?",
      cancel: "Voulez-vous annuler l'impression ?",
    },
    nl: {
      pause: "Wil je de printtaak pauzeren?",
      resume: "Wil je de printtaak hervatten?",
      cancel: "Wil je de printtaak annuleren?",
    },
    "zh-Hans": {
      pause: "您要暂停打印吗？",
      resume: "您要继续打印吗？",
      cancel: "您要取消打印吗？",
    },
  };
  // The English sentence's own words. "pause" is French too ("mettre en pause").
  const englishWords = new Set(["do", "you", "want", "to", "the", "print", "pause", "resume", "cancel"]);
  const alsoTheirs: Record<string, string[]> = { fr: ["pause"] };

  it.each(Object.keys(expected))("reads correctly in %s", (lang) => {
    for (const verb of VERBS) expect(confirmMessage(lang, verb)).toBe(expected[lang][verb]);
  });

  it.each(OTHERS)("%s: filled with pause, resume and cancel, no { and no English word", (lang) => {
    for (const verb of VERBS) {
      const text = confirmMessage(lang, verb);
      expect(text).not.toContain("{");
      expect(text).not.toContain("}");
      expect(text).toContain(localize(lang, `common.actions.${verb}`));
      const words = (text.toLowerCase().match(/\p{L}+/gu) ?? []).filter(
        (w) => englishWords.has(w) && !(alsoTheirs[lang] ?? []).includes(w),
      );
      expect(words, text).toEqual([]);
    }
  });

  it("follows the region to its base language", () => {
    expect(confirmMessage("de-CH", "pause")).toBe(expected.de.pause);
    expect(confirmMessage(undefined, "cancel")).toBe(expected.en.cancel);
  });
});

describe("D46: the lookup is unchanged", () => {
  it("gives a region its base language", () => {
    expect(localize("de-CH", "card.monitored_stats.Hotend")).toBe("Düse");
    expect(localize("fr-CA", "common.actions.close")).toBe("Fermer");
    expect(localize("es-419", "common.actions.save")).toBe("Guardar");
    expect(localize("nl", "card.progress.layer", { current: 3, total: 120 })).toBe("Laag 3 van 120");
    expect(localize("zh-Hans", "card.spool_settings.heading", { slot: 2 })).toBe("槽位 2");
    // zh-Hant has no strings of its own and is not Simplified Chinese
    expect(localize("zh-Hant", "common.actions.close")).toBe("Close");
  });

  it("still gives English for a key a language lacks", () => {
    const actions = (LANGUAGES.de.common as Tree).actions as Tree;
    const saved = actions.refresh;
    delete actions.refresh;
    try {
      expect(localize("de", "common.actions.refresh")).toBe("Refresh");
      expect(localize("de-CH", "common.actions.refresh")).toBe("Refresh");
      expect(localize("de", "common.actions.delete")).toBe("Löschen");
    } finally {
      actions.refresh = saved;
    }
    expect(localize("de", "common.actions.refresh")).toBe("Aktualisieren");
  });
});

describe("D46: names and units", () => {
  it("English says ACE, never colour box (B13-A1)", () => {
    const named = [...strings(en)].filter(([, text]) => /colou?r box/i.test(text)).map(([k]) => k);
    expect(named).toEqual([]);
    expect(localize("en", "panels.main.groups.ace")).toBe("ACE");
    expect(localize("en", "panels.main.cards.main.fields.ace_fw_version")).toBe("ACE firmware");
    expect(localize("en", "panels.main.cards.main.fields.ace_fw_update_available")).toBe("ACE update");
    expect(localize("en", "panels.print.slots")).toBe("ACE slots, one per colour in the file (for example 1, 2)");
    expect(localize("en", "card.configure.options.printer_art.kobra_s1_combo")).toBe("Enclosed with ACE");
  });

  it.each(OTHERS)("%s keeps product names and units", (lang) => {
    const theirs = strings(LANGUAGES[lang]);
    for (const [k, text] of strings(en)) {
      const t = theirs.get(k) ?? "";
      for (const word of ["Anycubic", "°C", "%", "X+", "Y+", "X−", "Y−", "3D"]) {
        expect(count(t, word), `${k}: ${word}`).toBeGreaterThanOrEqual(count(text, word));
      }
      // the second unit is never "ACE 2", which names the ACE 2 Pro (D45)
      expect(t, k).not.toMatch(/ACE 2\b/);
    }
  });
});
