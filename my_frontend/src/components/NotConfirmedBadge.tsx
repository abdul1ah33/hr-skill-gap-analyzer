import { CircleHelp } from "lucide-react";
import { t } from "../lib/i18n";

/** The last skill test didn't show this skill; HR decides what to do with it. */
export default function NotConfirmedBadge() {
  return (
    <span
      className="flex items-center gap-1 rounded-md bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:bg-amber-500/15 dark:text-amber-400"
      title={t("The last skill test did not show this skill. It still counts at its previous level until HR decides.")}
    >
      <CircleHelp className="size-3" />
      {t("Not confirmed")}
    </span>
  );
}
