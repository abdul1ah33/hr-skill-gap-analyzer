import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, ShieldAlert, TimerOff } from "lucide-react";

import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import SoftSkillsReport from "../components/SoftSkillsReport";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/card";
import { getRole } from "../lib/auth";
import {
  actionClasses,
  actionLabels,
  categoryLabels,
  formatDateTime,
  levelClasses,
  statusLabels,
} from "../lib/assessmentLabels";
import { getResult, toAssessmentError } from "../services/assessmentService";
import type { AssessmentResult, ProficiencyLevel } from "../types/assessment";

function LevelBadge({ level }: { level: ProficiencyLevel | null }) {
  return (
    <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${level ? levelClasses[level] : "bg-muted text-muted-foreground"}`}>
      {t(level ?? "None")}
    </span>
  );
}

export default function AssessmentResultPage() {
  const { id } = useParams();
  const [result, setResult] = useState<AssessmentResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isHr = getRole() === "HR";

  useEffect(() => {
    getResult(Number(id))
      .then(setResult)
      .catch((err) => setError(toAssessmentError(err).message));
  }, [id]);

  const backPath = isHr && result ? `/employees/${result.employee_id}` : isHr ? "/employees" : "/my/assessments";
  const backLabel = isHr ? t("Back to employee") : t("Back to my assessments");

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background px-6">
        <Card className="w-full max-w-lg">
          <CardContent className="flex flex-col items-center gap-4 p-8 text-center">
            <AlertTriangle className="h-8 w-8 text-destructive" />
            <p className="text-sm">{error}</p>
            <Link to={backPath} className="text-sm text-primary hover:underline">{backLabel}</Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!result) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-muted-foreground">{t("Loading...")}</div>;
  }

  const header = {
    submitted: { icon: CheckCircle2, title: t("Assessment submitted"), text: t("The skill levels below come from your answers.") },
    expired: { icon: TimerOff, title: t("Time ran out"), text: t("The test was graded with the answers saved before the time limit. Unanswered questions count as wrong.") },
    terminated: { icon: ShieldAlert, title: t("Assessment ended"), text: t("The test was ended after too many violations. It was graded, but skill levels were not changed.") },
  }[result.status as "submitted" | "expired" | "terminated"] ?? {
    icon: CheckCircle2, title: statusLabels[result.status], text: "",
  };
  const HeaderIcon = header.icon;

  return (
    <div className="min-h-screen bg-background px-6 py-10">
      <div className="mx-auto max-w-4xl space-y-6">
        <Link to={backPath} className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:underline">
          <ArrowLeft className="h-4 w-4" /> {backLabel}
        </Link>

        <Card>
          <CardHeader className="text-center">
            <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-primary/10">
              <HeaderIcon className="h-8 w-8 text-primary" />
            </div>
            <CardTitle className="text-2xl">{header.title}</CardTitle>
            <p className="mt-2 text-muted-foreground">{header.text}</p>
            <p className="mt-2 text-xs text-muted-foreground">
              {tn(result.position_title)} · {t("finished {{date}}", { date: formatDateTime(result.submitted_at) })}
              {result.administered_by === "hr_on_behalf" ? ` · ${t("administered by HR")}` : ""}
            </p>
          </CardHeader>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t("Part 1: Job skills")}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-start text-xs text-muted-foreground">
                    <th className="py-2 pe-4 font-medium">{t("Skill")}</th>
                    <th className="py-2 pe-4 font-medium">{t("Before → Assessed")}</th>
                    <th className="py-2 pe-4 font-medium">{t("Required")}</th>
                    <th className="py-2 pe-4 font-medium">{t("Correct")}</th>
                    <th className="py-2 font-medium">{t("Profile")}</th>
                  </tr>
                </thead>
                <tbody>
                  {result.skills.map((skill) => (
                    <tr key={skill.skill_id} className="border-b last:border-0">
                      <td className="py-3 pe-4">
                        <p className="font-medium capitalize">{tn(skill.skill_name)}</p>
                        <p className="text-xs text-muted-foreground">{categoryLabels[skill.category]}</p>
                      </td>
                      <td className="py-3 pe-4">
                        <div className="flex items-center gap-2">
                          <LevelBadge level={skill.claimed_level} />
                          <ArrowRight className="h-3 w-3 text-muted-foreground" />
                          <LevelBadge level={skill.assessed_level} />
                        </div>
                      </td>
                      <td className="py-3 pe-4"><LevelBadge level={skill.required_level} /></td>
                      <td className="py-3 pe-4 tabular-nums">{skill.correct} / {skill.total}</td>
                      <td className="py-3">
                        {skill.profile_action && (
                          <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${actionClasses[skill.profile_action]}`}>
                            {actionLabels[skill.profile_action]}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {result.skills.some((skill) => skill.profile_action === "not_confirmed") && (
              <p className="mt-4 text-sm text-muted-foreground">
                {t("\"Not confirmed\" means the test did not show the skill. It stays in the profile at its previous level until HR reviews it.")}
              </p>
            )}
          </CardContent>
        </Card>

        {result.soft_status && result.soft_status !== "skipped" && (
          <Card>
            <CardHeader>
              <CardTitle>{t("Part 2: Soft skills")}</CardTitle>
            </CardHeader>
            <CardContent>
              {result.soft_status === "pending" || result.soft_status === "in_progress" ? (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-sm text-muted-foreground">
                    {result.soft_status === "pending" ? t("Not started yet. It takes about 20 minutes.") : t("In progress. The time keeps running.")}
                  </p>
                  <Link to={`/assessments/${result.id}/soft`} className="text-sm font-medium text-primary hover:underline">
                    {result.soft_status === "pending" ? t("Start part 2") : t("Continue part 2")}
                  </Link>
                </div>
              ) : result.soft_skills ? (
                <SoftSkillsReport data={result.soft_skills} />
              ) : (
                <p className="text-sm text-muted-foreground">
                  {result.soft_status === "terminated"
                    ? t("Part 2 was ended after too many violations, so it has no result.")
                    : t("No situation was answered, so there is no result.")}
                </p>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
