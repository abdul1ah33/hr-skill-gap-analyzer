# Soft Skills Test

Part 2 of every skill assessment: 8 work situations, about 20 minutes. It measures 8 universal soft skills against
what the person's job needs according to O*NET. The result is a **separate section with its own score** in the gap
report; it never changes the readiness score, readiness status or skill diff.

The 120 situations are automatically checked but not yet reviewed by experts (see [Validation](#validation)). Say
"based on O*NET, using situational judgment tests", not "validated" or "certified".

See also: [Methodology summary](soft-skills-methodology.md) | [Skill assessment (part 1)](assessment.md)

---

## Flow

```
HR assigns once (or the employee starts)
        ▼
Part 1: job skills ── graded and saved ──► soft_status = pending     (ended for violations: skipped)
        ▼  the intro page of part 2 opens directly; "Do it later" is possible
Part 2: 4 soft skills x 2 situations, rank 4 actions from most to least effective
        ▼
soft_skill_results: one level per tested skill
        ▼
Gap report "Soft Skills" section + part 2 of the assessment result
```

| Rule | Detail |
|---|---|
| Which 4 skills | never tested first, then tested longest ago; among equals, the ones the job needs most compared with other jobs. The second test covers the other 4 |
| Which situations | one CrossFunctional and one Strategic per skill, preferring ones the employee hasn't seen |
| Time | 150 s per situation (`ASSESSMENT_SOFT_SECONDS_PER_SITUATION`) plus the normal grace time; can't be paused |
| Session, violations | same rules as part 1, with its own violation count. Ended for violations: no result, part 1 stays |
| Time runs out | scored; a skill without any answer gets no result instead of a bad one |
| New assessment started | an unfinished part 2 of an older one is closed |
| Hidden from the browser | the skill being measured and the correct order |

Why 4 skills x 2: in a simulation, one situation for each of the 8 skills placed 50% of people at the right level,
2 for each of 4 skills 63%, and the older 24-situation form 61%.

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

## Scoring (version `2026-12-29.v2`)

| Step | Rule |
|---|---|
| Situation | d = pairs of actions in a different order than the key (0-6). A random ranking averages 3 |
| Unanswered | d = 6, if the skill's other situation was answered |
| Advanced | mean d <= 0.5 |
| Intermediate | mean d <= 1.5 |
| Beginner | mean d <= 2.5 |
| Not shown | otherwise |
| Pattern | a non-constructive behaviour ranked 1st/2nd and above its key rank in both situations of a skill |

**Score:** each tested skill earns assessed / required level (not shown 0, Beginner 1, Intermediate 2, Advanced 3), at
most 1; the score is the average x 100. Untested skills don't count and are shown as "Not tested yet".

| Status | Rule |
|---|---|
| Meets what the job needs | 85 or more, and no skill two or more levels below the job. Shown as "Nearly meets" when there is a small gap |
| Some gaps | 50 or more |
| Large gaps | below 50 |

`app/soft_skills/scoring.py`, `insights.py`. Advice comes from `data/insights_library.json` (fixed text), so the same
answers always produce the same report.

## Courses for soft skill gaps

HR sees up to two of the company's own courses under each soft skill that needs work: in the gap report, the test
result and the PDF. Gemini (`app/ai/soft_course_matcher.py`) decides which courses teach which skill, once for the whole
catalog and not per employee: one call for the current courses, a second for the ended ones when a skill has no current
course. Invented courses and skills are dropped. The answer, with reasons in English and Arabic, is saved in
`soft_skill_course_matches` until the catalog changes or a course ends (`app/services/soft_course_service.py`). After
changing the instructions, raise `VERSION`. Only course titles are known, so the match can't judge a course's content.
The PDF never calls the AI: it only shows saved matches.

## Required levels

`app/soft_skills/required_levels.py`, data `data/onet_levels.json` (O*NET extract, CC BY 4.0, built by
`python -m app.scripts.build_onet_levels` from the git-ignored `datasets/O-net`).

1. **Occupation**, saved on the position (`onet_code`, `onet_source`): from the industry template, chosen by HR on the
   position page, or matched once by Gemini (then a near-exact title match). HR's choice is never replaced; a new
   title is matched again. If no match is possible the test still works, but without a score.
2. **Demand:** each anchor's O*NET rating (Skills Level LV, or Work Styles Impact WI) becomes its percentile among all
   O*NET occupations; a skill takes the mean of its anchors.
3. **Level:** lowest third Beginner, middle third Intermediate, highest third Advanced.
4. No rating for any anchor (Work Styles are rated for 891 occupations): the median of the other skills.
5. Titles with junior, trainee, intern, apprentice or entry-level: one level lower. The position's `level` field isn't
   used, because companies also write "Junior" for experienced staff who don't manage anyone.

Check the AI's matches for a new client: it sometimes picks a manager occupation for a non-manager role.

## Item bank

| File | Content |
|---|---|
| `data/sjt_bank.jsonl` | the bank, one `SJTItem` per line (`app/soft_skills/schemas.py`) |
| `data/golden_items.jsonl` | the reviewed calibration items |

Item ids look like `COL-S-004` (construct, tier F/C/S, number). Statuses:
`DRAFT -> LINT_PASSED / LINT_FAILED -> SME_VALIDATED / SME_REVISE -> RETIRED`. Only `LINT_PASSED` and
`SME_VALIDATED` items are used in tests.

### Current bank

All 120 items (8 constructs x 3 tiers x 5) are in `data/sjt_bank.jsonl`. The 3 golden items were reviewed
earlier; the other 117 were written by Claude (Opus 5.5) and self-reviewed against the item rules: a
defensible key order, four distinct strategies, no length or politeness cue, rule-bending ranked below
over-caution. Their provenance (`model: claude-opus-5-5`, `prompt_version: authored-2026-12-18`) says
"Not SME-validated". The self-review does not replace the blinded SME panel: run the SME packet below
before the results are used for decisions about people.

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

## Code map

| File | What |
|---|---|
| `app/soft_skills/` | engine without database access: items, choice of skills and situations, scoring, required levels, report section |
| `app/services/soft_assessment_service.py` | part 2: session, answers, violations, results, report section of an employee |
| `app/services/occupation_service.py` | O*NET occupation of a position |
| `app/models/soft_skill.py` | `assessment_soft_questions`, `soft_skill_results` |
| `my_frontend/src/pages/SoftSkillsTestPage.tsx` | the test |
| `my_frontend/src/components/SoftSkillsReport.tsx` | results for HR and the employee |
| `my_frontend/src/components/PositionSoftSkillsCard.tsx` | what a position needs, and changing its occupation |

## Limits

- Two situations per skill is a rough measure. In a simulation with assumed error rates, a strong person was almost
  never shown a false gap, a weak one was found in about 9 of 10 cases when the job needs Advanced, but only about 6 of
  10 when it needs Intermediate.
- About 1 in 8 people who rank at random still get Intermediate or better in a skill.
- It shows whether someone recognises effective behaviour, not how they behave.
