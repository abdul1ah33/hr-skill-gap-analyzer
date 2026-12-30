import type { CriticalAlert } from "../types/criticalSkill";
import { t } from "./i18n";
import { tn } from "./names";

export function alertText(alert: CriticalAlert): string {
  const values = {
    skill: tn(alert.skill),
    level: t(alert.employee_level ?? "None"),
    required: t(alert.required_level),
  };
  switch (alert.reason) {
    case "missing":
      return t("{{skill}}: missing (required: {{required}})", values);
    case "below_level":
      return t("{{skill}}: {{level}}, below the required level ({{required}})", values);
    case "not_confirmed":
      return t("{{skill}}: the last test did not confirm it", values);
    case "other_name":
      return t("{{skill}}: only found under another name, {{other}}. If it is the same skill, add it to the employee under this name.", {
        ...values,
        other: tn(alert.employee_skill ?? ""),
      });
  }
}
