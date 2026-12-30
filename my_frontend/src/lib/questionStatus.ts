import type { MissingQuestions } from "../types/questionBank";
import { t } from "./i18n";

const labels: Record<MissingQuestions["status"], string> = {
  waiting: t("Waiting"),
  writing: t("Writing questions..."),
  ready: t("Ready to check"),
  failed: t("Not finished"),
  skipped: t("Not written"),
};

const reasons: Record<NonNullable<MissingQuestions["reason"]>, string> = {
  quota: t("Gemini's usage limit was reached. The app tries again every hour."),
  busy: t("Gemini is overloaded or can't be reached. The app tries again every 10 minutes."),
  no_key: t("The AI is not set up on this server (GEMINI_API_KEY)."),
  error: t("The AI returned an error."),
  too_few: t("Too few questions passed the checks."),
  too_broad: t("This skill is too general for good questions. A more specific skill is better."),
};

export const statusLabel = (item: MissingQuestions) => labels[item.status];

export function statusReason(item: MissingQuestions): string | null {
  if (item.reason) return reasons[item.reason];
  if (item.status === "waiting") return t("The questions are written automatically, one skill at a time.");
  return null;
}
