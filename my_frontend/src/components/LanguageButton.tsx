import { Languages } from "lucide-react";

import { language, setLanguage } from "../lib/i18n";

/** Switches between English and Arabic; shows the name of the other language. */
export default function LanguageButton() {
  const next = language === "ar" ? "en" : "ar";
  return (
    <button
      type="button"
      lang={next}
      onClick={() => setLanguage(next)}
      className="flex h-9 shrink-0 items-center gap-2 rounded-xl px-3 text-sm font-medium transition-colors hover:bg-[var(--muted)]"
      style={{ border: "1px solid var(--border)", color: "var(--foreground)" }}
    >
      <Languages style={{ width: "16px", height: "16px", color: "var(--muted-foreground)" }} />
      {next === "ar" ? "العربية" : "English"}
    </button>
  );
}
