import { Check, Minus, TrendingUp } from "lucide-react";

import { t } from "../lib/i18n";
import { levelClasses } from "../lib/assessmentLabels";
import type { ProficiencyLevel } from "../types/assessment";
import type { SoftSkillEntry, SoftSkillSection } from "../types/softSkills";

const statusText = {
  meets_needs: { label: t("Meets what the job needs"), className: "text-emerald-700 dark:text-emerald-400" },
  some_gaps: { label: t("Some gaps for this job"), className: "text-amber-700 dark:text-amber-400" },
  large_gaps: { label: t("Large gaps for this job"), className: "text-red-700 dark:text-red-400" },
};

function Level({ level, empty }: { level: ProficiencyLevel | null; empty: string }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${level ? levelClasses[level] : "bg-muted text-muted-foreground"}`}>
      {level ? t(level) : empty}
    </span>
  );
}

function SkillCard({ skill }: { skill: SoftSkillEntry }) {
  const Icon = skill.status === "matched" ? Check : skill.status === "needs_improvement" ? TrendingUp : Minus;
  const iconClass =
    skill.status === "matched" ? "text-emerald-600 dark:text-emerald-400"
    : skill.status === "needs_improvement" ? "text-amber-600 dark:text-amber-400"
    : "text-muted-foreground";

  return (
    <div className="rounded-xl border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="flex items-center gap-2 text-sm font-semibold">
          <Icon className={`size-4 shrink-0 ${iconClass}`} /> {skill.name}
        </h4>
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          {t("Test level")} <Level level={skill.assessed_level} empty={t("Not shown")} />
          {skill.required_level && <>{t("Job needs")} <Level level={skill.required_level} empty="" /></>}
        </div>
      </div>

      <div className="mt-2 space-y-1 text-sm text-muted-foreground">
        <p>
          <span className="font-medium text-foreground">{t("Now:")} </span>
          {skill.assessed_behaviour ?? t("The answers did not show this skill yet.")}
        </p>
        {skill.status === "needs_improvement" && skill.required_behaviour && (
          <p><span className="font-medium text-foreground">{t("The job needs:")} </span>{skill.required_behaviour}</p>
        )}
        {skill.patterns.length > 0 && <p><span className="font-medium text-foreground">{t("Pattern:")} </span>{skill.patterns.join(" ")}</p>}
        {skill.why_it_matters && (
          <p><span className="font-medium text-foreground">{t("Why it matters:")} </span>{skill.why_it_matters}</p>
        )}
      </div>

      {skill.habits.length > 0 && (
        <div className="mt-3 rounded-lg bg-muted p-3">
          <p className="mb-1 text-xs font-semibold">{t("How to improve")}</p>
          <ol className="list-decimal space-y-1 ps-5 text-sm">
            {skill.habits.map((habit) => <li key={habit}>{habit}</li>)}
          </ol>
        </div>
      )}
    </div>
  );
}

/** Soft skills with their own score; used in the gap report and on the test result page. */
export default function SoftSkillsReport({ data }: { data: SoftSkillSection }) {
  const tested = data.skills.filter((s) => s.status !== "not_tested");
  const untested = data.skills.filter((s) => s.status === "not_tested");

  const hasGaps = tested.some((s) => s.status === "needs_improvement");

  if (tested.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        {t("No soft skills results yet. The soft skills test is part 2 of the skill assessment, so assign one to get them.")}
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-x-6 gap-y-2 sm:flex-row sm:items-center">
        {data.score !== null && data.status && (
          <div>
            <p className="text-3xl font-bold tabular-nums">
              {data.score}<span className="text-base font-medium text-muted-foreground"> / 100</span>
            </p>
            <p className={`text-sm font-semibold ${statusText[data.status].className}`}>
              {data.status === "meets_needs" && hasGaps ? t("Nearly meets what the job needs") : statusText[data.status].label}
            </p>
          </div>
        )}
        <p className="max-w-xl flex-1 text-sm text-muted-foreground">
          {data.occupation
            ? `${t("Compared with what O*NET data says \"{{occupation}}\" jobs need.", { occupation: data.occupation })} `
            : `${t("This position isn't matched to an O*NET occupation yet, so there is no score. HR can choose one on the position's page.")} `}
          {data.tested < data.total && t("Based on {{tested}} of {{total}} soft skills.", { tested: data.tested, total: data.total })}
        </p>
      </div>

      <div className="space-y-3">
        {tested.map((skill) => <SkillCard key={skill.construct_id} skill={skill} />)}
      </div>

      {untested.length > 0 && (
        <p className="text-sm text-muted-foreground">
          <span className="font-medium text-foreground">{t("Not tested yet:")} </span>
          {untested.map((s) => s.name).join(t(", "))}. {t("The next test covers these first.")}
        </p>
      )}
      <p className="text-xs text-muted-foreground">{data.note}</p>
    </div>
  );
}
