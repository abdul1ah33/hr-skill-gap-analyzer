import { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";

import { alertText } from "../lib/criticalAlert";
import { t } from "../lib/i18n";
import { getCriticalAlerts } from "../services/criticalSkillService";
import type { CriticalAlert } from "../types/criticalSkill";

const STYLES = {
  red: "border-red-300 bg-red-50 text-red-800 dark:border-red-500/40 dark:bg-red-500/10 dark:text-red-300",
  amber: "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-300",
};

/** The critical skills this employee doesn't have; give it a new key to check again. */
export default function CriticalSkillAlerts({ employeeId }: { employeeId: number }) {
  const [alerts, setAlerts] = useState<CriticalAlert[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    getCriticalAlerts(employeeId)
      .then((found) => active && setAlerts(found[0]?.alerts ?? []))
      .catch(() => active && setFailed(true));
    return () => {
      active = false;
    };
  }, [employeeId]);

  // Not silently: no alert would look like "everything is fine"
  if (failed) {
    return (
      <p role="alert" className={`rounded-2xl border p-4 text-sm ${STYLES.amber}`}>
        {t("The critical skills could not be checked. Please reload the page.")}
      </p>
    );
  }

  return (["red", "amber"] as const).map((severity) => {
    const found = alerts.filter((alert) => alert.severity === severity);
    if (found.length === 0) return null;
    return (
      <div key={severity} role="alert" className={`flex gap-3 rounded-2xl border p-5 ${STYLES[severity]}`}>
        <ShieldAlert className="mt-0.5 size-5 shrink-0" />
        <div className="space-y-2 text-sm">
          <p className="text-base font-bold">
            {severity === "red" ? t("Critical skills alert") : t("Critical skills to check")}
          </p>
          <ul className="list-disc space-y-1 ps-5 font-medium">
            {found.map((alert) => <li key={alert.skill}>{alertText(alert)}</li>)}
          </ul>
          <p>
            {severity === "red"
              ? t("Don't assign work that needs these skills without supervision until this is resolved.")
              : t("Check these skills before relying on them.")}
          </p>
        </div>
      </div>
    );
  });
}
