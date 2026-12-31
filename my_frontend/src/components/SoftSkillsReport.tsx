import {
  ArrowRight, Blocks, ChevronDown, CircleCheck, Compass, Ear, Handshake, Lightbulb, Scale, ShieldCheck, Target, UsersRound,
  Waves, type LucideIcon,
} from "lucide-react";
import { isAxiosError } from "axios";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { LEVELS, levelRank } from "../lib/assessmentLabels";
import { getRole } from "../lib/auth";
import { t, translateServerMessage } from "../lib/i18n";
import { getSoftSkillCourses } from "../services/gapAnalysisService";
import type { SoftSkillCourseMap, SoftSkillEntry, SoftSkillSection } from "../types/softSkills";
import ScoreRing from "./ScoreRing";
import SoftSkillCourses from "./SoftSkillCourses";

const statusText = {
  meets_needs: { label: t("Meets what the job needs"), color: "#34d399" },
  some_gaps: { label: t("Some gaps for this job"), color: "#fbbf24" },
  large_gaps: { label: t("Large gaps for this job"), color: "#fb7185" },
};

const icons: Record<string, LucideIcon> = {
  listening_perceptiveness: Ear,
  collaboration: UsersRound,
  conflict_negotiation: Handshake,
  problem_solving_judgment: Lightbulb,
  dependability: ShieldCheck,
  integrity: Scale,
  composure_adaptability: Waves,
  initiative_leadership: Compass,
};

// Green only when the job's level is known and reached
const tones = {
  gap: { icon: "bg-amber-500/15 text-amber-700 dark:text-amber-400", box: "bg-amber-500/12" },
  matched: { icon: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400", box: "bg-emerald-500/12" },
  unknown: { icon: "bg-accent text-accent-foreground", box: "bg-muted" },
};

const gapSize = (skill: SoftSkillEntry) =>
  skill.status === "needs_improvement" ? levelRank(skill.required_level) - levelRank(skill.assessed_level) : 0;

/** Three steps: filled up to the test level, outlined up to what the job needs. */
function Steps({ skill }: { skill: SoftSkillEntry }) {
  const has = levelRank(skill.assessed_level), needs = levelRank(skill.required_level);
  return (
    <span className="flex gap-1" aria-hidden="true">
      {LEVELS.map((level, index) => (
        <span
          key={level}
          className={`h-3 flex-1 rounded-[4px] ${
            index < has ? (skill.status === "matched" ? "bg-emerald-500" : "bg-[#6c63ff]")
            : index < needs ? "border-2 border-dashed border-amber-500 bg-amber-500/15" : "bg-border"
          }`}
        />
      ))}
    </span>
  );
}

function SkillRow({ skill, first, courses }: { skill: SoftSkillEntry; first: boolean; courses: ReactNode }) {
  const Icon = icons[skill.construct_id] ?? Blocks;
  const gap = gapSize(skill) > 0;
  const tone = tones[gap ? "gap" : skill.status === "matched" ? "matched" : "unknown"];
  const tested = skill.assessed_level ? t(skill.assessed_level) : t("Not shown");

  return (
    // The same name: opening one skill closes the others
    <details name="soft-skill" open={first} className="group overflow-hidden rounded-2xl border bg-card open:border-[#6c63ff]/50">
      <summary className="grid cursor-pointer list-none grid-cols-[auto_1fr_auto] items-center gap-x-4 gap-y-3 p-4 outline-none transition-colors hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset sm:grid-cols-[auto_1fr_14rem_auto] sm:px-5 [&::-webkit-details-marker]:hidden">
        <span className={`flex size-11 items-center justify-center rounded-xl ${tone.icon}`}>
          <Icon className="size-5.5" />
        </span>
        <span className="min-w-0">
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1 font-semibold">
            {skill.name}
            {first && gap && <span className="rounded-full bg-[#6c63ff] px-2.5 py-0.5 text-xs font-semibold text-white">{t("Start here")}</span>}
          </span>
        </span>
        <span className="order-last col-span-3 space-y-1.5 sm:order-none sm:col-span-1">
          <Steps skill={skill} />
          <span className="flex items-center justify-between gap-2 text-xs">
            <span><span className="block text-muted-foreground">{t("Test level")}</span><b className="font-semibold">{tested}</b></span>
            {skill.required_level && <span className="text-end"><span className="block text-muted-foreground">{t("Job needs")}</span><b className="font-semibold">{t(skill.required_level)}</b></span>}
          </span>
        </span>
        <ChevronDown className="size-5 text-muted-foreground transition-transform group-open:rotate-180" />
      </summary>

      <div className="space-y-5 border-t p-4 sm:p-5">
        <div className={`grid items-stretch gap-2 ${gap && skill.required_behaviour ? "md:grid-cols-[1fr_auto_1fr]" : ""}`}>
          <div className={`rounded-xl p-4 ${tone.box}`}>
            <p className="text-sm font-semibold">{t("Now")}</p>
            <p className="pt-1 leading-relaxed">{skill.assessed_behaviour ?? t("The answers did not show this skill yet.")}</p>
          </div>
          {gap && skill.required_behaviour && (
            <>
              <span className="hidden items-center text-muted-foreground md:flex"><ArrowRight className="size-5" /></span>
              <div className="rounded-xl bg-[#6c63ff]/12 p-4">
                <p className="text-sm font-semibold">{t("What the job needs")}</p>
                <p className="pt-1 leading-relaxed">
                  {/* The Beginner texts describe what is still weak, so they are not a goal */}
                  {skill.required_level === "Beginner" ? t("A basic level of this skill is enough for this job.") : skill.required_behaviour}
                </p>
              </div>
            </>
          )}
        </div>

        {skill.habits.length > 0 && (
          <div>
            <p className="pb-2.5 font-semibold">{t("How to improve")}</p>
            <ol className="grid gap-3 lg:grid-cols-3">
              {skill.habits.map((habit, index) => (
                <li key={habit} className="flex gap-3 rounded-xl border p-4 lg:flex-col">
                  <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-[#6c63ff] text-sm font-bold text-white" aria-hidden="true">{index + 1}</span>
                  <span className="text-sm leading-relaxed">{habit}</span>
                </li>
              ))}
            </ol>
          </div>
        )}

        {gap && courses}

        {(skill.why_it_matters || skill.patterns.length > 0) && (
          <div className="space-y-2 text-sm leading-relaxed text-muted-foreground">
            {skill.patterns.length > 0 && <p><span className="font-semibold text-foreground">{t("Pattern:")} </span>{skill.patterns.join(" ")}</p>}
            {skill.why_it_matters && (
              <p className="flex gap-2.5">
                <Lightbulb className="mt-0.5 size-4.5 shrink-0 text-amber-500" />
                <span><span className="font-semibold text-foreground">{t("Why it matters:")} </span>{skill.why_it_matters}</span>
              </p>
            )}
          </div>
        )}
      </div>
    </details>
  );
}

/** Soft skills with their own score; used in the gap report and on the test result page. */
export default function SoftSkillsReport({ data }: { data: SoftSkillSection }) {
  const untested = data.skills.filter((s) => s.status === "not_tested");
  // The largest gap first, the strengths last
  const tested = data.skills.filter((s) => s.status !== "not_tested").sort((a, b) => gapSize(b) - gapSize(a));
  const gaps = tested.filter((s) => gapSize(s) > 0);
  const strengths = tested.filter((s) => s.status === "matched");

  // Courses are for HR to assign, like the ones for job skills
  const showCourses = gaps.length > 0 && getRole() === "HR";
  const [courses, setCourses] = useState<SoftSkillCourseMap | null>(null);
  const [coursesError, setCoursesError] = useState("");
  const loadCourses = useCallback(() => {
    getSoftSkillCourses().then(setCourses).catch((err) => {
      const detail = isAxiosError(err) ? err.response?.data?.detail : undefined;
      setCoursesError(typeof detail === "string" ? translateServerMessage(detail) : t("Could not load course recommendations."));
    });
  }, []);
  useEffect(() => {
    if (showCourses) loadCourses();
  }, [showCourses, loadCourses]);

  if (tested.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        {t("No soft skills results yet. The soft skills test is part 2 of the skill assessment, so assign one to get them.")}
      </p>
    );
  }

  const status = data.score !== null && data.status ? statusText[data.status] : null;

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-5 rounded-2xl bg-[#1c1850] p-5 text-white sm:flex-row sm:items-center sm:gap-7 sm:p-6">
        {status && (
          <ScoreRing percent={data.score ?? 0} color={status.color} size={116}>
            <span className="text-4xl leading-none font-bold tabular-nums">{data.score}</span>
            <span dir="ltr" className="pt-1 text-xs text-white/70">/ 100</span>
          </ScoreRing>
        )}
        <div className="min-w-0 flex-1">
          {status && (
            <p className="text-xl font-bold sm:text-2xl" style={{ color: status.color }}>
              {data.status === "meets_needs" && gaps.length > 0 ? t("Nearly meets what the job needs") : status.label}
            </p>
          )}
          {gaps.length > 0 && <p className="pt-1 text-white/90">{t("Start with: {{skill}}", { skill: gaps[0].name })}</p>}
          <ul className="flex flex-wrap gap-2 pt-3 text-sm font-semibold">
            <li className="flex items-center gap-2 rounded-full bg-white/12 px-3 py-1.5"><Target className="size-4 text-[#fbbf24]" /> {t("To improve")}: {gaps.length}</li>
            <li className="flex items-center gap-2 rounded-full bg-white/12 px-3 py-1.5"><CircleCheck className="size-4 text-[#34d399]" /> {t("At the job's level")}: {strengths.length}</li>
          </ul>
        </div>
      </div>

      <div className="space-y-3">
        {tested.map((skill, index) => (
          <SkillRow
            key={skill.construct_id}
            skill={skill}
            first={index === 0}
            courses={showCourses && (
              <SoftSkillCourses
                courses={courses && (courses[skill.construct_id] ?? [])}
                error={coursesError}
                onRetry={() => { setCoursesError(""); loadCourses(); }}
              />
            )}
          />
        ))}
      </div>

      {untested.length > 0 && (
        <div className="text-sm">
          <p className="pb-2"><span className="font-semibold">{t("Not tested yet")}</span> <span className="text-muted-foreground">· {t("The next test covers these first.")}</span></p>
          <ul className="flex flex-wrap gap-2">
            {untested.map((s) => <li key={s.construct_id} className="rounded-full bg-muted px-3 py-1.5 text-muted-foreground">{s.name}</li>)}
          </ul>
        </div>
      )}

      <p className="border-t pt-4 text-xs leading-relaxed text-muted-foreground">
        {data.occupation
          ? `${t("Compared with what O*NET data says \"{{occupation}}\" jobs need.", { occupation: data.occupation })} `
          : `${t("This position isn't matched to an O*NET occupation yet, so there is no score. HR can choose one on the position's page.")} `}
        {data.tested < data.total && `${t("Based on {{tested}} of {{total}} soft skills.", { tested: data.tested, total: data.total })} `}
        {data.note}
      </p>
    </div>
  );
}
