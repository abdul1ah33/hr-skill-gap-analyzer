# Soft Skills Engine Core (Checkpoint 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the pure-Python core of the soft-skills SJT engine: constructs, schemas, Kendall-tau scoring and
proficiency, diagnostic report, linter and O*NET-derived required levels, all covered by pytest.

**Architecture:** A new package `backend/app/soft_skills/` with no database access. Data files (bank, insight library,
O*NET extract) live in `app/soft_skills/data/`. Gemini is only used behind an injectable callable (occupation picker),
so every test runs offline.

**Tech Stack:** Python 3.12, Pydantic 2.13, pytest 8, `textstat` (new), `google-genai` 2.18 (existing).

**Spec:** `docs/superpowers/specs/2026-12-15-soft-skills-sjt-engine-design.md`

## Global Constraints

- Proficiency values exactly `"Beginner"`, `"Intermediate"`, `"Advanced"`.
- Knowledge instruction text, verbatim: `Rank the following actions from MOST effective (1) to LEAST effective (4) in this situation.`
- Scoring version string: `2026-12-15.v1`.
- English only. No DB tables, endpoints or UI in this checkpoint.
- Soft-skill output never touches `readiness_score`, `readiness_status` or `skill_diff`.
- Logging via `logging.getLogger(__name__)`; no `basicConfig` inside the package.
- Tests live in `backend/tests/soft_skills/`, marked `unit`; run from `backend/` with `.venv/Scripts/python.exe -m pytest`.
- Commit messages in the repo's style (`feat: ...`), no Co-Authored-By line.

## Review Focus

1. A ranking that repeats an option or uses an unknown id must be rejected before scoring, not scored as 0.
2. A submission answering items from the bank that are not `LINT_PASSED`/`SME_VALIDATED`, or an unknown item id, raises `ScoringError`.
3. A construct answered with no Strategic item can never be Advanced.
4. A position title that matches no occupation well returns `None` (no required levels) instead of a wrong occupation.
5. Linter on texts with numbers, hyphens and apostrophes ("don't", "follow-up", "3 days") counts words the same way everywhere.

---

### Task 1: Constructs and schemas

**Files:**
- Create: `backend/app/soft_skills/__init__.py`, `constructs.py`, `schemas.py`
- Modify: `backend/requirements.txt` (add `textstat` pinned to the installed version)
- Test: `backend/tests/soft_skills/__init__.py`, `test_schemas.py`

**Interfaces:**
- Produces (`schemas.py`): `ConstructId`, `Tier` (`Foundational|CrossFunctional|Strategic`), `Proficiency`, `ItemStatus`,
  `OptionId` (`A-D`), `BehaviorTag` (`constructive, tactical, avoidant, compliant, over_controlling, escalating_early,
  deflecting, aggressive, rule_bending`), `KNOWLEDGE_INSTRUCTION`, `SJTOption`, `SJTItem` (property `band_of(option_id)`,
  `key: dict[OptionId,int]`), `Provenance`, `LintIssue`, `LintReport`, `SMEValidation`, `ItemResponse`
  (`ranking: list[OptionId] | None`), `SoftSkillSubmission`, `Inversion`, `ItemScore`, `ConstructResult`,
  `SoftSkillScoringResult`, `RequiredLevel`, `ImprovementArea`, `SoftSkillDiagnosticReport`, `ConstructGap`,
  `SoftSkillGapSection`.
- Produces (`constructs.py`): `OnetElement`, `Construct` (frozen dataclasses: `id, code, name, definition, anchors,
  level_elements, behavioral_anchors`), `CONSTRUCTS: dict[ConstructId, Construct]`, `CONSTRUCT_BY_CODE`, `TIER_CODES =
  {"Foundational":"F","CrossFunctional":"C","Strategic":"S"}`. Codes: LSP, COL, CNG, PSJ, DEP, INT, CAD, ILD.

- [ ] Step 1: tests: valid item round-trips JSON; duplicate key ranks / 3 options / wrong instruction / id prefix not
  matching construct+tier (`COL-S-001` on a `dependability` item) each raise `ValidationError`; `ItemResponse` with
  `["A","A","B","C"]` or `["A","B","C","E"]` raises; `ranking=None` allowed; all 8 constructs present with unique codes.
- [ ] Step 2: run, expect import failure. Step 3: implement. Step 4: run, pass. Step 5: commit.

### Task 2: Scoring

**Files:** Create `backend/app/soft_skills/scoring.py`; Test `test_scoring.py`

**Interfaces:**
- Consumes Task 1 schemas.
- Produces: `SCORING_VERSION`, `class ScoringError(ValueError)`, `discordant_pairs(ranking, key) -> int`,
  `kendall_tau(d: int, n: int = 4) -> float`, `score_from_d(d: int, n: int = 4) -> float`,
  `score_item(item, response) -> ItemScore`, `construct_proficiency(scores: list[ItemScore]) -> tuple[Proficiency, str]`,
  `detect_patterns(scores) -> dict[ConstructId, list[str]]` plus cross-test patterns,
  `score_submission(submission, bank: Mapping[str, SJTItem]) -> SoftSkillScoringResult`.

- [ ] Step 1: tests (values exact):
  - perfect `[A,B,C,D]` vs key A1 B2 C3 D4: d=0, tau 1.0, score 100.0, no inversions, no red flag.
  - total inversion `[D,C,B,A]`: d=6, tau -1.0, score 0.0, red flag.
  - nuance swap `[B,A,C,D]`: d=1, score 83.33 (round 2), one `nuance` inversion, no red flag.
  - red flag `[D,A,B,C]` (rank-4 first): d=3, red flag; `[A,B,D,C]` (rank-4 third): no red flag;
    `[B,C,D,A]` (rank-1 last): red flag.
  - unanswered: score 0, `answered=False`, no inversions/red flag.
  - proficiency: three d=1 items incl. Strategic, no red flag -> Advanced; same without Strategic item -> Intermediate;
    d=(0,0,2) with a red flag on one -> Intermediate; d=(2,2,3) -> Beginner; two red flags with mean d<=2 -> Beginner.
  - patterns: `avoidant` option ranked top-2 in 2 items of one construct -> pattern `avoidant` with both item ids.
  - `score_submission` with unknown item id or a `DRAFT` item -> `ScoringError`; duplicate item ids -> `ScoringError`.
- [ ] Steps 2-5: fail, implement, pass, commit.

### Task 3: Diagnostic report and gap section

**Files:** Create `backend/app/soft_skills/insights.py`, `data/insights_library.json`; Test `test_insights.py`

**Interfaces:**
- Consumes scoring results and `RequiredLevel` (Task 1).
- Produces: `load_insights_library(path=None) -> dict`, `build_diagnostic_report(result, required: Mapping[ConstructId,
  RequiredLevel] | None = None) -> SoftSkillDiagnosticReport`, `build_gap_section(result, required) ->
  SoftSkillGapSection`, `to_employee_skill_rows(result) -> list[dict]` (`{"skill", "level", "verified": True}`).
- Library shape: `{"constructs": {cid: {"why_it_matters", "habits": [3], "reflection": [2]}}, "patterns": {tag:
  {"description", "impact", "habit"}}}` for all 8 constructs and all non-`constructive` tags.

- [ ] Step 1: tests: library has every construct and tag with 3 habits; a construct below required level produces an
  `ImprovementArea` with exactly 3 habits; with an `avoidant` pattern the third habit is the pattern habit and
  `what_to_improve` names the pattern; a construct at or above required level with no flags is listed in strengths; the
  report always carries the provisional caveat; gap section marks `matched` / `needs_improvement` per construct and has
  no readiness fields.
- [ ] Steps 2-5.

### Task 4: Linter

**Files:** Create `backend/app/soft_skills/linter.py`; Test `test_linter.py`

**Interfaces:** `LintConfig` (dataclass, defaults from spec), `count_words(text) -> int` (regex `[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*`),
`lint_item(item, config=DEFAULT_CONFIG) -> LintReport`. Issue codes: `SCENARIO_LENGTH`, `OPTION_LENGTH_PARITY`,
`READING_GRADE_SCENARIO`, `READING_GRADE_OPTION`, `OPTION_GRADE_SPREAD` (warning), `KEY_LONGEST` (warning),
`JARGON`, `GENDERED_LANGUAGE`, `IDIOM`, `DUPLICATE_OPTIONS` (token Jaccard >= 0.6). `passed` is false iff any error.

- [ ] Step 1: tests: a clean fixture item passes; 60-word scenario fails `SCENARIO_LENGTH`; one option 40% longer than
  mean fails parity; "he"/"chairman" flagged; "deploy the API" flagged as jargon; "ballpark" flagged as idiom; two
  near-identical options flagged; `count_words("don't follow-up 3 days") == 4`.
- [ ] Steps 2-5.

### Task 5: Required levels from O*NET

**Files:** Create `backend/app/soft_skills/required_levels.py`, `backend/app/scripts/build_onet_levels.py`,
`data/onet_levels.json` (generated), `data/onet_occupation_overrides.json` (`{}`); Test `test_required_levels.py`
with a small inline table (no dependency on git-ignored datasets).

**Interfaces:** `build_onet_levels(dataset_dir: Path) -> dict` (shape `{"attribution", "cut_points": {eid: [c1, c2]},
"occupations": {soc: {"title", "levels": {eid: lv}}}}`, cut points = mid-rank percentile tertiles),
`load_onet_levels(path=None)`, `tier_for(lv, cuts) -> Proficiency` (<= c1 Beginner, <= c2 Intermediate, else Advanced); picker signature `(title, description, all_occupations) -> soc | None`,
`required_levels_for_occupation(soc, table, position_level: str | None = None) -> dict[ConstructId, RequiredLevel]`,
`shortlist_occupations(title, table, k=10) -> list[tuple[str, str, float]]`, `OccupationMatch` (soc, title, method
`override|llm|fuzzy`, score), `match_occupation(title, table, picker=None, overrides=None, min_score=0.5) -> OccupationMatch | None`,
`gemini_occupation_picker(api_key, model="gemini-3.5-flash-lite") -> Callable[[str, list], str | None]`.

- [ ] Step 1: tests: tie at cut goes lower; multi-anchor mean of tiers rounds half up (B+A -> I, I+A -> A);
  `integrity`/`composure_adaptability` take the median of the other six with `source="onet_proxy"`; "Junior" level
  shifts down one, floor Beginner; "Senior" no shift; override wins over picker; picker returning a code not in the
  shortlist is ignored and fuzzy top result used if score >= min_score; nonsense title returns `None`.
- [ ] Step 2-4. Step 5: run the build script against `datasets/O-net`, check 910 occupations, commit JSON + code.

### Task 6: Checkpoint review

- [ ] Full test suite passes; review the diff against the spec; fix findings; update spec if behaviour changed.
