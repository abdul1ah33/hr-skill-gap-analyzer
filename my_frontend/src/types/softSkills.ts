import type { AdministeredBy, ProficiencyLevel } from "./assessment";

export type SoftStatus = "pending" | "in_progress" | "submitted" | "expired" | "terminated" | "skipped";

// ─── Taking part 2 ───────────────────────────────────────────────────────────

export interface SoftQuestion {
  question_id: number;
  scenario: string;
  options: { id: number; text: string }[];
  /** Option ids from most to least effective; null when unanswered. */
  ranking: number[] | null;
}

export interface SoftTest {
  assessment_id: number;
  administered_by: AdministeredBy | null;
  position_title: string | null;
  remaining_seconds: number;
  seconds_per_question: number;
  violation_count: number;
  max_violations: number;
  questions: SoftQuestion[];
}

export interface SoftSession {
  session_token: string;
  test: SoftTest;
}

// ─── Results ─────────────────────────────────────────────────────────────────

export interface SoftSkillEntry {
  construct_id: string;
  name: string;
  definition: string;
  status: "matched" | "needs_improvement" | "not_tested" | "no_requirement";
  assessed_level: ProficiencyLevel | null; // null and tested: not shown
  required_level: ProficiencyLevel | null;
  assessed_behaviour: string | null;
  required_behaviour: string | null;
  patterns: string[];
  why_it_matters: string | null;
  habits: string[];
  assessed_at: string | null;
}

export interface SoftSkillSection {
  score: number | null;
  status: "meets_needs" | "some_gaps" | "large_gaps" | null;
  tested: number;
  total: number;
  occupation: string | null;
  skills: SoftSkillEntry[];
  note: string;
}

/** One of the company's own courses, the same for every employee. */
export interface SoftSkillCourse {
  course_id: number;
  title: string;
  start_date: string | null;
  end_date: string | null;
  justification: string;
}

/** By construct_id; a skill that no course teaches is missing. */
export type SoftSkillCourseMap = Record<string, SoftSkillCourse[]>;

// ─── What a position needs ───────────────────────────────────────────────────

export interface Occupation {
  code: string;
  title: string;
}

export interface PositionSoftSkills {
  occupation: Occupation | null;
  source: "template" | "manual" | "ai" | null;
  skills: { name: string; required_level: ProficiencyLevel }[];
}
