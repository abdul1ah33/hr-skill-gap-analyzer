import { type ReactNode, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, HeartHandshake, ShieldAlert, Target, TimerOff, Trophy, type LucideIcon } from "lucide-react";

import { t } from "../lib/i18n";
import { tn } from "../lib/names";
import LevelSteps from "../components/LevelSteps";
import ScoreRing from "../components/ScoreRing";
import SoftSkillsReport from "../components/SoftSkillsReport";
import { Card, CardContent } from "../components/ui/card";
import { useCountUp } from "../hooks/useCountUp";
import { getRole } from "../lib/auth";
import {
  actionClasses,
  actionLabels,
  formatDateTime,
  levelRank,
  statusLabels,
} from "../lib/assessmentLabels";
import { getResult, toAssessmentError } from "../services/assessmentService";
import type { AssessmentResult, SkillResult } from "../types/assessment";

const meetsJob = (skill: SkillResult) => skill.assessed_level !== null && levelRank(skill.assessed_level) >= levelRank(skill.required_level);

function Section({ title, text, icon: Icon, color, children }: {
  title: string;
  text?: string;
  icon: LucideIcon;
  color: string;
  children: ReactNode;
}) {
  return (
    <section className="overflow-hidden rounded-2xl border bg-card">
      <div className="flex items-center gap-3 border-b px-4 py-4 sm:px-6">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl" style={{ background: `${color}1f`, color }}>
          <Icon className="size-5" />
        </span>
        <div>
          <h2 className="text-base">{title}</h2>
          {text && <p className="text-sm text-muted-foreground">{text}</p>}
        </div>
      </div>
      <div className="p-4 sm:p-6">{children}</div>
    </section>
  );
}

function SkillBox({ skill }: { skill: SkillResult }) {
  const ok = meetsJob(skill);
  return (
    <li className={`flex flex-col gap-4 rounded-2xl border-2 p-4 sm:p-5 ${ok ? "border-emerald-500/30 bg-emerald-500/5" : "border-amber-500/35 bg-amber-500/5"}`}>
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-base first-letter:uppercase">{tn(skill.skill_name)}</h3>
        {skill.profile_action && (
          <span className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-semibold ${actionClasses[skill.profile_action]}`}>
            {actionLabels[skill.profile_action]}
          </span>
        )}
      </div>
      <div className="space-y-2.5">
        <LevelSteps label={t("Test result")} level={skill.assessed_level} color={ok ? "#10b981" : "#f59e0b"} />
        <LevelSteps label={t("The job needs")} level={skill.required_level} color="#6c63ff" />
      </div>
      <p className="mt-auto flex flex-wrap justify-between gap-x-4 gap-y-1 border-t pt-3 text-sm text-muted-foreground">
        <span>{t("{{correct}} of {{total}} answers correct", { correct: skill.correct, total: skill.total })}</span>
        <span>{t("Level before the test: {{level}}", { level: t(skill.claimed_level ?? "None") })}</span>
      </p>
    </li>
  );
}

export default function AssessmentResultPage() {
  const { id } = useParams();
  const [result, setResult] = useState<AssessmentResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isHr = getRole() === "HR";
  const reached = result?.skills.filter(meetsJob) ?? [];
  const toImprove = result?.skills.filter((skill) => !meetsJob(skill)) ?? [];
  const percent = result?.skills.length ? Math.round((reached.length / result.skills.length) * 100) : 0;
  const shownReached = useCountUp(reached.length);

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
  const sum = (key: "correct" | "total") => result.skills.reduce((all, skill) => all + skill[key], 0);

  return (
    <div className="min-h-screen bg-background px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-5xl space-y-6">
        <Link to={backPath} className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:underline">
          <ArrowLeft className="h-4 w-4" /> {backLabel}
        </Link>

        <section className="relative overflow-hidden rounded-3xl bg-[#1c1850] p-5 text-white sm:p-8">
          <span className="demo-glow end-[-12rem] top-[-14rem] bg-[#6c63ff]" />
          <div className="relative flex flex-col gap-6 sm:flex-row sm:items-center sm:gap-8">
            {result.skills.length > 0 && (
              <ScoreRing percent={percent} color={percent === 100 ? "#34d399" : percent > 0 ? "#fbbf24" : "#fb7185"} size={140}>
                <span className="text-4xl font-bold leading-none tabular-nums">
                  {shownReached}<span className="text-xl font-medium text-white/65"> / {result.skills.length}</span>
                </span>
                <span className="max-w-20 pt-1.5 text-xs leading-tight text-white/75">{t("skills reached")}</span>
              </ScoreRing>
            )}
            <div className="min-w-0">
              <h1 className="flex items-center gap-2.5 text-2xl font-bold text-white! sm:text-3xl">
                <HeaderIcon className="size-7 shrink-0 text-[#a78bfa]" /> {header.title}
              </h1>
              <p className="max-w-xl pt-2 leading-relaxed text-white/80">{header.text}</p>
              <p className="pt-3 text-sm text-white/65">
                {tn(result.position_title)} · {t("finished {{date}}", { date: formatDateTime(result.submitted_at) })}
                {result.administered_by === "hr_on_behalf" ? ` · ${t("administered by HR")}` : ""}
              </p>
            </div>
          </div>
          <dl className="relative grid grid-cols-2 gap-3 pt-6 sm:grid-cols-4">
            {[
              { label: t("Correct answers"), value: `${sum("correct")} / ${sum("total")}` },
              { label: t("At the job's level"), value: reached.length },
              { label: t("To improve"), value: toImprove.length },
              { label: t("Soft skills"), value: result.soft_skills?.score != null ? `${result.soft_skills.score} / 100` : "—" },
            ].map(({ label, value }) => (
              <div key={label} className="rounded-2xl bg-white/10 px-4 py-3">
                <dt className="text-xs text-white/70">{label}</dt>
                <dd className="text-xl font-bold tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
        </section>

        {toImprove.length > 0 && (
          <Section
            title={`${t("Skills to improve")} (${toImprove.length})`}
            text={t("The test result is below what the job needs.")}
            icon={Target} color="#f59e0b"
          >
            <ul className="grid gap-4 md:grid-cols-2">
              {toImprove.map((skill) => <SkillBox key={skill.skill_id} skill={skill} />)}
            </ul>
            {toImprove.some((skill) => skill.profile_action === "not_confirmed") && (
              <p className="pt-4 text-sm text-muted-foreground">
                {t("\"Not confirmed\" means the test did not show the skill. It stays in the profile at its previous level until HR reviews it.")}
              </p>
            )}
          </Section>
        )}

        {reached.length > 0 && (
          <Section
            title={`${t("Skills at the right level")} (${reached.length})`}
            text={t("The test result is what the job needs, or better.")}
            icon={Trophy} color="#10b981"
          >
            <ul className="grid gap-4 md:grid-cols-2">
              {reached.map((skill) => <SkillBox key={skill.skill_id} skill={skill} />)}
            </ul>
          </Section>
        )}

        {result.soft_status && result.soft_status !== "skipped" && (
          <Section title={t("Part 2: Soft skills")} text={t("How you act at work, for example with other people or under pressure.")} icon={HeartHandshake} color="#3b82f6">
              {result.soft_status === "pending" || result.soft_status === "in_progress" ? (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-sm text-muted-foreground">
                    {result.soft_status === "pending" ? t("Not started yet. It takes about 20 minutes.") : t("In progress. The time keeps running.")}
                  </p>
                  <Link to={`/assessments/${result.id}/soft`} className="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-2.5 text-sm font-semibold text-white">
                    {result.soft_status === "pending" ? t("Start part 2") : t("Continue part 2")} <ArrowRight className="size-4" />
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
          </Section>
        )}
      </div>
    </div>
  );
}
