import i18next from "i18next";

import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { storageKey } from "./site";

export type Language = "en" | "ar";

// index.html reads the same key to set the direction before the first paint
const STORAGE_KEY = storageKey("hr-app-language");

export const language: Language = localStorage.getItem(STORAGE_KEY) === "ar" ? "ar" : "en";

/** For dates. Arabic uses the digits 0-9, like the scores and the rest of the app. */
export const locale = language === "ar" ? "ar-EG-u-nu-latn" : undefined;

i18next.init({
  lng: language,
  resources: { en: { translation: en }, ar: { translation: ar } },
  // The English text is the key, so it may contain "." and ":"
  keySeparator: false,
  nsSeparator: false,
  initAsync: false,
  interpolation: { escapeValue: false }, // React escapes
});

/**
 * The text in the current language. The key is the English text; without a
 * translation it is shown as it is. With `count`, ar.json has a form for each
 * Arabic plural (_zero, _one, _two, _few, _many, _other).
 */
export function t(text: string, values?: Record<string, string | number>): string {
  return i18next.t(text, values ?? {}) as string;
}

/** Reloads the page, so texts in constants outside components change too. */
export function setLanguage(next: Language) {
  localStorage.setItem(STORAGE_KEY, next);
  window.location.reload();
}

// Server messages that contain a value
const SERVER_PATTERNS: [RegExp, string][] = [
  [/^An employee with the email (?<value>.+) already exists\.$/, "An employee with the email {{value}} already exists."],
  [/^An employee with the phone number (?<value>.+) already exists\.$/, "An employee with the phone number {{value}} already exists."],
  [/^Too many wrong passwords\. Try again in (?<value>\d+) minute\(s\)\.$/, "Too many wrong passwords. Try again in {{value}} minutes."],
];

/** The backend answers in English; messages without a translation stay English. */
export function translateServerMessage(message: string): string {
  for (const [pattern, text] of SERVER_PATTERNS) {
    const value = pattern.exec(message)?.groups?.value;
    if (value) return t(text, { value });
  }
  return t(message);
}
