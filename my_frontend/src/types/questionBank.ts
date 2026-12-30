import type { SkillLevel } from "./positionSkill";

/** A skill that can't be tested yet, and where its questions are. */
export interface MissingQuestions {
  skill_id: number;
  skill_name: string;
  status: "waiting" | "writing" | "ready" | "failed" | "skipped";
  reason: "quota" | "busy" | "no_key" | "error" | "too_few" | "too_broad" | null;
  new_questions: number;
  positions: number;
}

export interface NewQuestion {
  id: number;
  level: SkillLevel;
  text: string;
  arabic: string | null;
  options: { text: string; arabic: string | null; is_correct: boolean }[];
}
