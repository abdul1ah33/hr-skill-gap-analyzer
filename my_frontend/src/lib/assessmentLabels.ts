import { locale, t } from "./i18n";
import type {
  AssessmentStatus,
  GapCategory,
  NotAssessableSkill,
  ProfileAction,
} from "../types/assessment";
import type { SoftStatus } from "../types/softSkills";

export const statusLabels: Record<AssessmentStatus, string> = {
  assigned: t("Assigned"),
  in_progress: t("In progress"),
  submitted: t("Submitted"),
  expired: t("Time ran out"),
  terminated: t("Terminated"),
  cancelled: t("Cancelled"),
};

export const softStatusLabels: Record<SoftStatus, string> = {
  pending: t("Not started"),
  in_progress: t("In progress"),
  submitted: t("Done"),
  expired: t("Time ran out"),
  terminated: t("Ended"),
  skipped: t("Skipped"),
};

export const statusClasses: Record<AssessmentStatus, string> = {
  assigned: "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-400",
  in_progress: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400",
  submitted: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
  expired: "bg-orange-100 text-orange-700 dark:bg-orange-500/15 dark:text-orange-400",
  terminated: "bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-400",
  cancelled: "bg-muted text-muted-foreground",
};

export const categoryLabels: Record<GapCategory, string> = {
  matched: t("Matched"),
  needs_improvement: t("Needs improvement"),
  unmatched: t("Missing"),
};

export const actionLabels: Record<ProfileAction, string> = {
  confirmed: t("Level confirmed"),
  upgraded: t("Level raised"),
  downgraded: t("Level lowered"),
  created: t("Skill added"),
  not_confirmed: t("Not confirmed"),
  removed: t("Skill removed"),
  no_change: t("No change"),
  not_applied: t("Not applied"),
};

export const actionClasses: Record<ProfileAction, string> = {
  confirmed: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
  upgraded: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
  created: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
  downgraded: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400",
  not_confirmed: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400",
  removed: "bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-400",
  no_change: "bg-muted text-muted-foreground",
  not_applied: "bg-muted text-muted-foreground",
};

export const notAssessableLabels: Record<NotAssessableSkill["reason"], string> = {
  no_question_bank: t("No questions yet"),
  insufficient_questions: t("Not enough questions"),
  over_limit: t("Next test (limit reached)"),
};

export const LEVELS = ["Beginner", "Intermediate", "Advanced"];
/** 1 to 3, or 0 without a level. */
export const levelRank = (level: string | null) => LEVELS.indexOf(level ?? "") + 1;

export const levelClasses: Record<string, string> = {
  Beginner: "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-400",
  Intermediate: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400",
  Advanced: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400",
};

export function formatDateTime(value: string | null): string {
  return value ? new Date(value).toLocaleString(locale) : "—";
}

export function formatClock(totalSeconds: number): string {
  const seconds = Math.max(0, Math.floor(totalSeconds));
  const minutes = Math.floor(seconds / 60);
  return `${String(minutes).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}
