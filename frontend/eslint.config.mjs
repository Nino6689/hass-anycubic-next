import js from "@eslint/js";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist/", "node_modules/", "python/"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    rules: {
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
      eqeqeq: ["error", "smart"],
    },
  },
  {
    // D47: every number the card and panel write out goes through
    // src/lib/number.ts, in the user's number format. Fixed-point and locale
    // formatting anywhere else in src/ is an error.
    files: ["src/**/*.ts"],
    ignores: ["src/lib/number.ts"],
    rules: {
      "no-restricted-properties": [
        "error",
        { property: "toFixed", message: "Write numbers with formatNumber() from src/lib/number.ts (D47)." },
        { property: "toPrecision", message: "Write numbers with formatNumber() from src/lib/number.ts (D47)." },
        { property: "toLocaleString", message: "Write numbers with formatNumber() from src/lib/number.ts (D47)." },
        { object: "Intl", property: "NumberFormat", message: "Only src/lib/number.ts builds number formats (D47)." },
      ],
    },
  },
);
