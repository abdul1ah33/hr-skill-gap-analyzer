# Soft Skills Validation Pipeline and Generator (Checkpoint 3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kendall's W SME pipeline, pilot item analysis, and the Gemini SJT generator with a critic pass, then 3
golden items reviewed against the standards.

**Architecture:** `app/soft_skills/validation/` (pure Python + numpy) and `app/soft_skills/generator.py` (Gemini
behind an injectable `LLMCall`), CLI in `app/scripts/sjt_sme_review.py`. Golden items in `data/golden_items.jsonl`.

**Tech Stack:** Python 3.12, Pydantic 2.13, numpy 2.5, google-genai 2.18.

**Spec:** `docs/superpowers/specs/2026-12-15-soft-skills-sjt-engine-design.md`

## Global Constraints

- Everything from the Checkpoint 2 plan's constraints.
- Promotion rule: W >= 0.70 AND SME mean-rank order puts the key's rank-1 option strictly first and rank-4 option
  strictly last; at least 3 raters (5 recommended: with n = 4 options and m = 3 raters, W = 0.70 gives p ~ 0.10).
- SME packets never contain key ranks, rationales, tags or the A-D option ids; display labels are W, X, Y, Z,
  shuffled per rater and item with a recorded seed.
- Generated items get their key ranks assigned to random letters (seeded), never "A is best".

## Review Focus

1. A rater file with a missing, repeated or out-of-range rank for an item is rejected with the row named.
2. Items with zero variance in pilot data do not crash alpha/omega (they are reported and excluded).
3. A Gemini response that fails schema validation counts as a failed attempt, not a crash.
4. A ratings file for an item the packet key does not know is rejected.
5. Generator retries feed the lint errors back to the model.

---

### Task 1: Kendall's W and SME packet ✅
Files: `validation/__init__.py`, `validation/kendall_w.py`, `validation/sme_packet.py`, `app/scripts/sjt_sme_review.py`;
tests `test_kendall_w.py`, `test_sme_packet.py`.
Interfaces: `kendall_w(rankings: list[Mapping[str,int]]) -> ConcordanceResult(w, chi_square, df, p_value,
mean_ranks, mean_spearman)`, `chi_square_sf(x, df)`, `export_packet(items, rater_ids, out_dir, seed) -> Path`,
`load_ratings(packet_dir) -> dict[item_id, list[dict[option_id,int]]]`, `apply_sme_ratings(items, ratings,
threshold=0.70, min_raters=3) -> list[SJTItem]`.
Tests: perfect agreement W = 1; two opposite raters W = 0; hand-computed W for a 3x4 case; chi_square_sf(7.815, 3)
~ 0.05 and (11.345, 3) ~ 0.01; packet files contain no key data and different orders per rater; round trip
export -> fill -> load -> apply promotes a consistent item and marks a disputed one SME_REVISE; W high but SMEs
agree on a different best option -> SME_REVISE; invalid rank rows rejected.

### Task 2: Pilot item analysis ✅
Files: `validation/item_analysis.py`; test `test_item_analysis.py`.
Interfaces: `cronbach_alpha(m)`, `mcdonald_omega(m)` (one factor, iterated principal axis on the correlation
matrix), `corrected_item_total(m)`, `option_endorsement(responses)`, `analyse_scale(m, item_ids) -> ScaleAnalysis`.
Tests: parallel items alpha 1.0; hand-computed alpha; simulated one-factor data (loading 0.7, 4 items, N 5000) omega
0.79 +- 0.02; zero-variance item excluded and reported.

### Task 3: Generator with critic ✅
Files: `generator.py`; test `test_generator.py` (fake LLM).
Interfaces: `LLMCall = Callable[[str system, str prompt, type[BaseModel] schema], str json]`,
`gemini_llm(api_key, model)`, `TENSIONS: dict[ConstructId, list[str]]`, `generate_item(construct_id, tier,
item_number, llm, tension=None, rng=None, max_attempts=3) -> SJTItem`.
Tests: key ranks land on shuffled letters; critic output is what gets linted; lint errors appear in the retry
prompt; schema-invalid JSON counts as an attempt; after max attempts the item is LINT_FAILED with its report;
provenance records model, prompt version, critic passes.

### Task 4: Golden items ✅
Generate one item for each of 3 constructs at 3 tiers, lint, review each against the item standards (realism,
neutrality, plausible rank 3-4, no length or politeness cue), fix or regenerate, save to `data/golden_items.jsonl`.
