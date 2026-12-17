"""
Pydantic models for the soft-skills SJT engine.

Structure is enforced here (4 options, ranks 1-4 used once, the fixed knowledge
instruction, item id format). Content quality (lengths, readability, wording) is
the linter's job, so a flawed draft can still be loaded and reported on.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.soft_skills.constructs import (
    CONSTRUCTS,
    TIER_CODES,
    ConstructId,
    Proficiency,
    Tier,
)

KNOWLEDGE_INSTRUCTION = (
    "Rank the following actions from MOST effective (1) to LEAST effective (4) in this situation."
)

OptionId = Literal["A", "B", "C", "D"]
KeyRank = Literal[1, 2, 3, 4]
Band = Literal["Optimal", "Acceptable", "Suboptimal", "Counterproductive"]
ItemStatus = Literal["DRAFT", "LINT_FAILED", "LINT_PASSED", "SME_VALIDATED", "SME_REVISE", "RETIRED"]
BehaviorTag = Literal[
    "constructive",
    "tactical",
    "avoidant",
    "compliant",
    "over_controlling",
    "escalating_early",
    "deflecting",
    "aggressive",
    "rule_bending",
]

BAND_BY_RANK: dict[int, Band] = {1: "Optimal", 2: "Acceptable", 3: "Suboptimal", 4: "Counterproductive"}

# Statuses whose items may be used in a scored test
SCORABLE_STATUSES: frozenset[str] = frozenset({"LINT_PASSED", "SME_VALIDATED"})

_ITEM_ID = re.compile(r"^([A-Z]{3})-([FCS])-(\d{3})$")


# ---------------------------------------------------------------------------
# Item bank
# ---------------------------------------------------------------------------
class SJTOption(BaseModel):
    option_id: OptionId
    text: str = Field(..., min_length=1)
    key_rank: KeyRank
    behavior_tag: BehaviorTag
    rationale: str = Field(..., min_length=1, description="Why the option sits at its rank.")
    blindspot_if_overrated: Optional[str] = Field(
        None, description="What it indicates when this option is ranked better than its key rank."
    )
    blindspot_if_underrated: Optional[str] = Field(
        None, description="What it indicates when this option is ranked worse than its key rank."
    )

    @property
    def band(self) -> Band:
        return BAND_BY_RANK[self.key_rank]


class Provenance(BaseModel):
    source: Literal["llm", "human", "llm_edited"] = "llm"
    model: Optional[str] = None
    prompt_version: Optional[str] = None
    critic_passes: int = 0
    created_at: Optional[datetime] = None
    notes: Optional[str] = None


class LintIssue(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    message: str


class LintReport(BaseModel):
    passed: bool
    issues: list[LintIssue] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)


class SMEValidation(BaseModel):
    n_raters: int
    kendall_w: float
    chi_square: float
    p_value: float
    mean_ranks: dict[OptionId, float]
    key_match: bool = Field(..., description="SME consensus puts the key's best and worst options first and last.")
    validated_at: Optional[datetime] = None


class SJTItem(BaseModel):
    item_id: str
    construct_id: ConstructId
    tier: Tier
    tension_type: str = Field(..., min_length=1)
    scenario: str = Field(..., min_length=1)
    instruction: str = KNOWLEDGE_INSTRUCTION
    options: list[SJTOption] = Field(..., min_length=4, max_length=4)
    status: ItemStatus = "DRAFT"
    version: int = 1
    provenance: Provenance = Field(default_factory=Provenance)
    lint: Optional[LintReport] = None
    sme: Optional[SMEValidation] = None

    @field_validator("instruction")
    @classmethod
    def _knowledge_instruction(cls, value: str) -> str:
        if value != KNOWLEDGE_INSTRUCTION:
            raise ValueError("instruction must be the fixed knowledge-based ranking instruction")
        return value

    @model_validator(mode="after")
    def _structure(self) -> "SJTItem":
        ids = [o.option_id for o in self.options]
        if sorted(ids) != ["A", "B", "C", "D"]:
            raise ValueError("options must use ids A, B, C and D exactly once")
        ranks = sorted(o.key_rank for o in self.options)
        if ranks != [1, 2, 3, 4]:
            raise ValueError("key ranks must use 1, 2, 3 and 4 exactly once")
        best = next(o for o in self.options if o.key_rank == 1)
        if best.behavior_tag not in ("constructive", "tactical"):
            raise ValueError("the rank-1 option must be tagged constructive or tactical")

        match = _ITEM_ID.match(self.item_id)
        if not match:
            raise ValueError("item_id must look like COL-S-007")
        code, tier_code, _ = match.groups()
        if CONSTRUCTS[self.construct_id].code != code:
            raise ValueError(f"item_id prefix {code} does not match construct {self.construct_id}")
        if TIER_CODES[self.tier] != tier_code:
            raise ValueError(f"item_id tier code {tier_code} does not match tier {self.tier}")
        # Keep options in A-D order so serialisation is stable
        self.options = sorted(self.options, key=lambda o: o.option_id)
        return self

    @property
    def key(self) -> dict[str, int]:
        return {o.option_id: o.key_rank for o in self.options}

    def option(self, option_id: str) -> SJTOption:
        return next(o for o in self.options if o.option_id == option_id)

    def band_of(self, option_id: str) -> Band:
        return self.option(option_id).band


# ---------------------------------------------------------------------------
# Submission
# ---------------------------------------------------------------------------
class ItemResponse(BaseModel):
    item_id: str
    ranking: Optional[list[OptionId]] = Field(
        None, description="Option ids from most effective to least effective; None when unanswered."
    )
    response_ms: Optional[int] = Field(None, ge=0)

    @field_validator("ranking")
    @classmethod
    def _permutation(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is not None and sorted(value) != ["A", "B", "C", "D"]:
            raise ValueError("ranking must contain A, B, C and D exactly once")
        return value


class SoftSkillSubmission(BaseModel):
    employee_id: int
    assessment_id: Optional[int] = None
    form_id: str
    responses: list[ItemResponse] = Field(..., min_length=1)
    submitted_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
class Inversion(BaseModel):
    kind: Literal["nuance", "moderate", "polar"]
    better_option: OptionId = Field(..., description="Option with the better (lower) key rank.")
    worse_option: OptionId
    better_key_rank: KeyRank
    worse_key_rank: KeyRank


class ItemScore(BaseModel):
    item_id: str
    construct_id: ConstructId
    tier: Tier
    answered: bool
    discordant_pairs: int = Field(..., ge=0, le=6)
    kendall_tau: float
    score: float = Field(..., ge=0, le=100)
    inversions: list[Inversion] = Field(default_factory=list)
    red_flag: bool = False
    top_two_tags: list[BehaviorTag] = Field(
        default_factory=list, description="Behaviour tags of the options the employee placed 1st and 2nd."
    )


class ConstructResult(BaseModel):
    construct_id: ConstructId
    items_scored: int
    mean_score: float
    tier_scores: dict[Tier, float]
    red_flags: int
    proficiency: Proficiency
    rule_applied: str
    patterns: list[BehaviorTag] = Field(default_factory=list)
    pattern_evidence: dict[str, list[str]] = Field(default_factory=dict)
    item_scores: list[ItemScore]


class SoftSkillScoringResult(BaseModel):
    employee_id: int
    assessment_id: Optional[int] = None
    form_id: str
    scoring_version: str
    constructs: list[ConstructResult]
    cross_test_patterns: dict[str, list[str]] = Field(
        default_factory=dict, description="Tag -> item ids, for tags in the top 2 on 3+ items across the test."
    )


# ---------------------------------------------------------------------------
# Required levels, diagnostic report, gap section
# ---------------------------------------------------------------------------
class RequiredLevel(BaseModel):
    construct_id: ConstructId
    level: Proficiency
    source: Literal["onet", "onet_proxy"]
    soc_code: str
    occupation_title: str
    element_levels: dict[str, float] = Field(default_factory=dict)
    rule: str


class ImprovementArea(BaseModel):
    construct_id: ConstructId
    construct_name: str
    onet_anchors: list[str]
    assessed_level: Proficiency
    required_level: Optional[Proficiency] = None
    pattern_codes: list[BehaviorTag] = Field(default_factory=list)
    what_to_improve: str
    why_it_matters: str
    how_to_improve: list[str] = Field(..., min_length=3, max_length=3)
    reflection_checkpoints: list[str]
    evidence_item_ids: list[str]


class SoftSkillDiagnosticReport(BaseModel):
    employee_id: int
    scoring_version: str
    strengths: list[ConstructId]
    improvement_areas: list[ImprovementArea]
    caveats: str


class ConstructGap(BaseModel):
    construct_id: ConstructId
    construct_name: str
    assessed_level: Proficiency
    required_level: Optional[Proficiency] = None
    status: Literal["matched", "needs_improvement", "no_requirement"]
    required_level_provenance: Optional[RequiredLevel] = None


class SoftSkillGapSection(BaseModel):
    employee_id: int
    scoring_version: str
    occupation: Optional[str] = None
    constructs: list[ConstructGap]
    report: SoftSkillDiagnosticReport
