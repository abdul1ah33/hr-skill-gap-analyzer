import type { SoftSkillSection } from "./softSkills";

// ─── Skill Diff ───────────────────────────────────────────────────────────────

export interface MatchedSkill {
  skill: string;
  employee_level: string;
  required_level: string;
  priority: "Essential" | "Optional";
  verified?: boolean; // level set by a skill assessment
  not_confirmed?: boolean; // the last test did not show it
}

export interface NeedsImprovementSkill {
  skill: string;
  employee_level: string;
  required_level: string;
  priority: "Essential" | "Optional";
  verified?: boolean;
  not_confirmed?: boolean;
}

export interface UnmatchedSkill {
  skill: string;
  employee_level: null;
  required_level: string;
  priority: "Essential" | "Optional";
}

export interface AdditionalSkill {
  skill: string;
  employee_level: string;
  verified?: boolean;
  not_confirmed?: boolean;
}

export interface SkillDiff {
  matched: MatchedSkill[];
  needs_improvement: NeedsImprovementSkill[];
  unmatched: UnmatchedSkill[];
  additional_skills: AdditionalSkill[];
}

// ─── Gap Analysis Report ──────────────────────────────────────────────────────

export interface UpskillRecommendation {
  skill: string;
  gap_type: "Needs Improvement" | "Unmatched";
  priority: "Essential" | "Optional";
  tactical_steps: string[];
  estimated_timeline: string;
  suggested_resources: string[];
}

export interface BonusSkillAnalysis {
  skill: string;
  is_relevant: boolean;
  leverage_evaluation: string;
}

export interface ReconciledSkill {
  target_skill: string;
  employee_skill: string;
  match_status: "Matched" | "Needs Improvement";
  justification: string;
}

export type ReadinessStatus = "Ready" | "Nearly Ready" | "Needs Upskilling" | "Major Gaps" | "Not a Fit";

export interface GapAnalysisReport {
  readiness_score: number;
  readiness_status: ReadinessStatus;
  /** Set when a missing essential skill lowered the score. */
  score_limit: { score_without_limit: number; missing_skills: string[] } | null;
  managerial_summary: string;
  upskill_pathways: UpskillRecommendation[];
  bonus_skills_analysis: BonusSkillAnalysis[];
  core_strengths: string[];
  reconciled_skills: ReconciledSkill[];
}

// ─── Full API Response ────────────────────────────────────────────────────────

export interface SkillGapResult {
  employee_id: number;
  job_title: string;
  skill_diff: SkillDiff;
  gap_analysis: GapAnalysisReport;
  generated_at: string;
  /** A separate section with its own score. */
  soft_skills: SoftSkillSection;
}

// ─── Course Recommendations ───────────────────────────────────────────────────

export interface RecommendedCourse {
  course_id: number;
  title: string;
  start_date: string | null;
  end_date: string | null;
  addressed_gaps: string[];
  priority: "Essential" | "Optional";
  justification: string;
}

export interface UnaddressedGap {
  skill: string;
  priority: "Essential" | "Optional";
  reason: string;
}

export interface CourseRecommendations {
  summary: string;
  recommended_courses: RecommendedCourse[];
  unaddressed_gaps: UnaddressedGap[];
}
