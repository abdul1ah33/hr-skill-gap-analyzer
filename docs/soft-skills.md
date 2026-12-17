# Soft Skills Assessment Engine

A role-agnostic soft-skills test: one bank of situational judgment test (SJT) items measures 8 universal
constructs for any employee. Results go into a **separate soft-skills section** of the gap analysis; they do not
change the hard-skill readiness score, readiness status or skill diff.

**Status:** engine, validation pipeline and generator implemented (`backend/app/soft_skills/`). Not built yet:
database tables, API endpoints and test screens (delivery reuses the assessment session design later).
The bank is complete (120 items, all `LINT_PASSED`) but not yet SME-validated: use it for a pilot with
`allow_unvalidated=True`, and run the SME review before scored use (see [Validation](#validation)).

See also: design `docs/superpowers/specs/2026-12-15-soft-skills-sjt-engine-design.md` |
[Methodology summary](soft-skills-methodology.md) | [Hard-skill assessment](assessment.md)

---

## Flow

```
Bank (data/sjt_bank.jsonl, SME_VALIDATED items)
        │  assemble_form(bank, seed)            1 item per construct x tier = 24 items, ~60 min
        ▼
Employee ranks 4 actions per situation (most -> least effective)
        │  SoftSkillSubmission
        ▼
evaluate_soft_skills(submission, bank, position_title, position_level, position_description, picker)
        ├─ score_submission     Kendall tau per item, red flags, patterns, level per construct
        ├─ match_occupation     position -> O*NET occupation (override / Gemini / near-exact title)
        ├─ required_levels      O*NET Level tertiles -> Beginner / Intermediate / Advanced per construct
        └─ build_gap_section    matched / needs_improvement + diagnostic report
        ▼
SoftSkillGapSection  (stored and shown next to GapAnalysisReport, never merged into it)
```

## The 8 constructs

| Code | Construct | O*NET anchors |
|---|---|---|
| LSP | Listening & Social Perceptiveness | 2.A.1.b Active Listening, 2.B.1.a Social Perceptiveness |
| COL | Collaboration & Coordination | 1.D.2.d Cooperation, 2.B.1.b Coordination |
| CNG | Conflict & Negotiation | 2.B.1.d Negotiation, 2.B.1.c Persuasion |
| PSJ | Problem Solving & Judgment | 2.B.2.i Complex Problem Solving, 2.B.4.e Judgment and Decision Making, 2.A.2.a Critical Thinking |
| DEP | Dependability & Accountability | 1.D.3.c Dependability, 2.B.5.a Time Management |
| INT | Integrity & Ethical Judgment | 1.D.3.d Integrity |
| CAD | Composure & Adaptability | 1.D.4.b Self-Control, 1.D.4.a Stress Tolerance, 1.D.1.f Adaptability |
| ILD | Initiative & Leadership | 1.D.1.e Initiative, 1.D.1.i Leadership Orientation |

Definitions and Beginner / Intermediate / Advanced behavioural anchors: `app/soft_skills/constructs.py`.
Work Styles IDs are the revised `1.D.*` codes (O*NET 30.1+, checked against the 31.1 Content Model Reference);
the pre-2025 `1.C.*` codes no longer exist.

## Scoring (version `2026-12-15.v1`, provisional)

| Step | Rule |
|---|---|
| Item | d = discordant pairs vs the key (0-6); tau = 1 - d/3; score = 100 (1 - d/6). Random ranking averages 50. |
| Red flag | worst option placed 1st or 2nd, or best option placed 4th |
| Unanswered | score 0, no flags or patterns |
| Advanced | mean d <= 1, every answered Strategic item d <= 1, no red flags |
| Intermediate | mean d <= 2, at most 1 red flag |
| Beginner | otherwise |
| Pattern | a non-constructive behaviour tag ranked 1st/2nd and above its key rank on 2+ items of a construct |

`app/soft_skills/scoring.py`. Advice comes from `data/insights_library.json` (fixed, reviewed text), so the same
answers always produce the same report.

## Required levels

`app/soft_skills/required_levels.py`, data `data/onet_levels.json` (O*NET extract, CC BY 4.0, built by
`python -m app.scripts.build_onet_levels` from the git-ignored `datasets/O-net`).

1. Occupation: `data/onet_occupation_overrides.json` (`{"position title in lowercase": "SOC code"}`) first, then
   Gemini choosing from all 923 O*NET occupations using title and description, then a near-exact title match.
2. Each anchor's O*NET rating (Skills Level LV, or Work Styles Impact WI for Work Styles) is placed in its tertile
   across all occupations (mid-rank percentile cut points); a construct takes the mean of its anchors' tiers.
3. If O*NET has no rating for any of a construct's anchors in the occupation (Work Styles are rated for 891
   occupations), the construct takes the median of the others (`source: onet_proxy`; about 2% of cases).
4. Junior / entry / trainee / intern / apprentice positions: one level lower.

Check the matches once per client and add overrides where Gemini picks a manager occupation for a
non-manager role (seen in testing: "Yard Planner", now overridden to 13-1081.02 Logistics Analysts).

## Item bank

| File | Content |
|---|---|
| `data/sjt_bank.jsonl` | the bank, one `SJTItem` per line (`app/soft_skills/schemas.py`) |
| `data/golden_items.jsonl` | the reviewed calibration items |

Item ids look like `COL-S-004` (construct, tier F/C/S, number). Statuses:
`DRAFT -> LINT_PASSED / LINT_FAILED -> SME_VALIDATED / SME_REVISE -> RETIRED`. Only `LINT_PASSED` and
`SME_VALIDATED` items can be scored; forms use `SME_VALIDATED` only unless `allow_unvalidated=True` (pilot).

### Current bank

All 120 items (8 constructs x 3 tiers x 5) are in `data/sjt_bank.jsonl`. The 3 golden items were reviewed
earlier; the other 117 were written by Claude (Opus 5.5) and self-reviewed against the item rules: a
defensible key order, four distinct strategies, no length or politeness cue, rule-bending ranked below
over-caution. Their provenance (`model: claude-opus-5-5`, `prompt_version: authored-2026-12-18`) says
"Not SME-validated". The self-review does not replace the blinded SME panel: run the SME packet below
before any scored, decision-relevant use.

### Generating

The Gemini generator below can fill empty slots or replace retired items.

```bash
# from backend/
python -m app.scripts.build_sjt_bank --dry-run      # slots still empty
python -m app.scripts.build_sjt_bank                # 5 per tier per construct = 120 items, resumable
python -m app.scripts.build_sjt_bank --retry-failed # regenerate LINT_FAILED items
```

Each item: Gemini draft -> adversarial critic (pairwise key check, cartoon villains, length and politeness cues,
jargon, construct fit) -> linter; lint errors go back to the critic (up to 4 attempts). Models
`gemini-3.5-flash`, then `gemini-3.8-flash`, then `gemini-3-flash-preview` by default (`--model`, comma-separated;
the next model takes over when one is out of quota or unavailable); `gemini-3.5-flash-lite` produced indefensible keys in the golden-item review. Calls are
spaced for the free tier (15 per minute); a daily quota stops the run with exit code 2, and re-running continues.

## Validation

1. **Linter** (`linter.py`, automatic): scenario 70-110 words; options within ±20% of the mean length;
   Flesch-Kincaid scenario <= 10 and options <= 12; no industry jargon, idioms, gendered words or closing
   sentence that cues the answer; no near-duplicate options. Warnings: key option longest, names, acronyms.
2. **SME review** (`validation/sme_packet.py`, `kendall_w.py`):
   ```bash
   python -m app.scripts.sjt_sme_review export --raters r1,r2,r3,r4,r5 --out sme_round1 --seed 2026
   # send each reviewer rater_<id>.csv + README.txt; keep packet_key.json private
   python -m app.scripts.sjt_sme_review apply --packet sme_round1
   ```
   `SME_VALIDATED` when Kendall's W >= 0.70 and the reviewers' mean ranks put the key's best option first and worst
   option last. Use 5 reviewers: with 3, W = 0.70 is not significant (p ~ 0.10).
3. **Pilot analysis** (`validation/item_analysis.py`): Cronbach's alpha, McDonald's omega, corrected item-total
   correlations, alpha-if-deleted and option endorsement per construct, from real results
   (`score_matrix(results, construct_id)`).

## Integration with the gap analysis

Current gap analysis (`app/services/gap_analysis_service.py`) returns `employee_id`, `job_title`, `skill_diff` and
`gap_analysis` (`GapAnalysisReport`). The soft-skills section is added beside them, not inside:

```python
from app.core.config import GEMINI_API_KEY
from app.soft_skills.bank import bank_by_id, load_bank
from app.soft_skills.required_levels import gemini_occupation_picker
from app.soft_skills.service import evaluate_soft_skills

section = evaluate_soft_skills(
    submission,                                   # SoftSkillSubmission from the test session
    bank_by_id(load_bank()),
    position_title=employee.position.title,
    position_level=employee.position.level,
    position_description=employee.position.description,
    picker=gemini_occupation_picker(GEMINI_API_KEY),
)
response["soft_skills"] = section.model_dump()   # separate key; readiness fields untouched
```

When the database layer is built, store the occupation match per position (it changes only with the title) and
the scored result per assessment, with `scoring_version` and the bank item versions, so old reports can be
explained after thresholds change.
