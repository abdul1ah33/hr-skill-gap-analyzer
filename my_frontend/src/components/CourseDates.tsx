import { locale, t } from "../lib/i18n";

const formatDate = (date: string) =>
  new Date(`${date}T00:00`).toLocaleDateString(locale ?? "en-GB", { day: "numeric", month: "short", year: "numeric" });

/** When the course runs; ended courses are suggested because the catalog repeats. */
export default function CourseDates({ start, end }: { start: string | null; end: string | null }) {
  if (end && new Date(`${end}T23:59:59`) < new Date()) {
    return (
      <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:text-amber-400">
        {t("Ended {{date}}: ask about the next run", { date: formatDate(end) })}
      </span>
    );
  }
  if (!start) return null;
  return (
    <span className="text-xs text-muted-foreground">
      {end ? t("{{start}} to {{end}}", { start: formatDate(start), end: formatDate(end) }) : formatDate(start)}
    </span>
  );
}
