import { Link } from "react-router-dom";

import { t } from "../../lib/i18n";
import { tn } from "../../lib/names";
import { formatDateTime, softStatusLabels, statusClasses, statusLabels } from "../../lib/assessmentLabels";
import { FINISHED_STATUSES, type AssessmentSummary } from "../../types/assessment";

interface Props {
  assessments: AssessmentSummary[];
  emptyText: string;
}

/** Past and current assessments with a link to each finished result. */
export default function AssessmentHistoryTable({ assessments, emptyText }: Props) {
  if (assessments.length === 0) {
    return <p className="text-sm text-muted-foreground">{emptyText}</p>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="stack-table w-full text-sm">
        <thead>
          <tr className="border-b text-start text-xs text-muted-foreground">
            <th className="py-2 pe-4 font-medium">{t("Status")}</th>
            <th className="py-2 pe-4 font-medium">{t("Position")}</th>
            <th className="py-2 pe-4 font-medium">{t("Skills")}</th>
            <th className="py-2 pe-4 font-medium">{t("Soft skills")}</th>
            <th className="py-2 pe-4 font-medium">{t("Taken by")}</th>
            <th className="py-2 pe-4 font-medium">{t("Started")}</th>
            <th className="py-2 pe-4 font-medium">{t("Finished")}</th>
            <th className="py-2 font-medium" />
          </tr>
        </thead>
        <tbody>
          {assessments.map((assessment) => (
            <tr key={assessment.id} className="border-b last:border-0">
              <td className="py-3 pe-4">
                <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${statusClasses[assessment.status]}`}>
                  {statusLabels[assessment.status]}
                </span>
              </td>
              <td data-label={t("Position")} className="py-3 pe-4">{assessment.position_title ? tn(assessment.position_title) : "—"}</td>
              <td data-label={t("Skills")} className="py-3 pe-4">{assessment.skill_count || "—"}</td>
              <td data-label={t("Soft skills")} className="py-3 pe-4">{assessment.soft_status ? softStatusLabels[assessment.soft_status] : "—"}</td>
              <td data-label={t("Taken by")} className="py-3 pe-4">
                {assessment.administered_by === "hr_on_behalf" ? t("HR") : assessment.administered_by === "self" ? t("Employee") : "—"}
              </td>
              <td data-label={t("Started")} className="py-3 pe-4">{formatDateTime(assessment.started_at)}</td>
              <td data-label={t("Finished")} className="py-3 pe-4">{formatDateTime(assessment.submitted_at)}</td>
              <td className="py-3 text-end">
                {FINISHED_STATUSES.includes(assessment.status) && (
                  <Link to={`/assessments/${assessment.id}/result`} className="text-sm font-medium text-primary hover:underline">
                    {t("View result")}
                  </Link>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
