"""
LLM generator for construct-focused, context-independent SJT items.

Per attempt:
    1. draft   - Gemini writes a scenario and 4 options with intended ranks 1-4
    2. critic  - a second, adversarial call reviews the draft against the item
                 standards (cartoon villains, length / politeness cues, jargon,
                 construct fit, key defensibility) and returns a revised item
    3. lint    - the deterministic linter checks the revised item
A lint failure sends the item back to the critic with the lint errors; a response
that is not valid JSON, or has a broken rank structure, starts a fresh draft. After
max_attempts the last linted item is returned as LINT_FAILED (or RuntimeError if no
attempt produced a usable item).

Key ranks are assigned to random option letters so the best answer is not always A.
Generated items are drafts for SME review: LINT_PASSED is not validation.
"""
from __future__ import annotations

import json
import logging
import random
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, ValidationError

from app.soft_skills.constructs import CONSTRUCTS, TIER_CODES, ConstructId, Tier
from app.soft_skills.linter import apply_lint
from app.soft_skills.schemas import KNOWLEDGE_INSTRUCTION, BehaviorTag, Provenance, SJTItem

logger = logging.getLogger(__name__)

PROMPT_VERSION = "sjt-gen-2026-12-17.v1"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DRAFT_TEMPERATURE = 0.9
CRITIC_TEMPERATURE = 0.2

# (system, prompt, response schema, temperature) -> JSON text
LLMCall = Callable[[str, str, type[BaseModel], float], str]


# ---------------------------------------------------------------------------
# Structured output schemas
# ---------------------------------------------------------------------------
class DraftOption(BaseModel):
    intended_rank: int = Field(..., ge=1, le=4, description="1 = most effective, 4 = least effective.")
    behavior_tag: BehaviorTag
    text: str = Field(..., description="One sentence, 18-26 words, starting with an action verb.")
    rationale: str = Field(..., description="Why this action sits at this rank, in terms of the construct.")
    blindspot_if_overrated: Optional[str] = Field(
        None, description="What ranking this option too high reveals. Null for rank 1."
    )
    blindspot_if_underrated: Optional[str] = Field(
        None, description="What ranking this option too low reveals. Null for rank 4."
    )


class DraftItem(BaseModel):
    tension_type: str
    scenario: str = Field(..., description="70-110 words, second person, no names, no industry jargon.")
    options: list[DraftOption] = Field(..., min_length=4, max_length=4)


class CriticReview(BaseModel):
    problems: list[str] = Field(..., description="Every problem found in the draft; empty if none.")
    revised: DraftItem


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------
TENSIONS: dict[str, list[str]] = {
    "listening_perceptiveness": [
        "a colleague's words and tone do not match",
        "a request that seems simple but hides a different need",
        "a quiet team member who disagrees but does not say so",
        "a customer or colleague who is upset about something other than what they complain about",
        "feedback that is received defensively",
        "a meeting where one person dominates and others disengage",
    ],
    "collaboration": [
        "a missed handoff between two people",
        "two colleagues duplicating the same work without knowing",
        "a shared deadline where one contributor has gone silent",
        "a teammate who keeps changing a shared plan without telling others",
        "a request for help that conflicts with your own deadline",
        "a new team member who is left out of shared decisions",
    ],
    "conflict_negotiation": [
        "two colleagues who both need the same limited resource",
        "a peer who publicly criticises your work",
        "a disagreement about how a task should be done",
        "a colleague who keeps missing agreed commitments to you",
        "two teams with conflicting priorities for the same week",
        "a request you think is unreasonable from someone you depend on",
    ],
    "problem_solving_judgment": [
        "a recurring problem that everyone works around",
        "a decision needed today with incomplete information",
        "a quick fix that would hide the real cause",
        "conflicting instructions from two people",
        "a plan that starts failing halfway through",
        "an unusual error that nobody has seen before",
    ],
    "dependability": [
        "realising you cannot finish a promised task on time",
        "a mistake in your own work that nobody has noticed yet",
        "too many commitments in the same week",
        "a task you agreed to that turns out to be bigger than expected",
        "a forgotten follow-up that someone is waiting on",
        "covering for an absent colleague on top of your own work",
    ],
    "integrity": [
        "pressure from a senior person to bend a rule",
        "a colleague reporting results more favourably than they are",
        "an offer of a personal benefit linked to a work decision",
        "noticing a shortcut that breaks a policy but saves time",
        "being asked to keep quiet about a known problem",
        "credit for work being given to the wrong person",
    ],
    "composure_adaptability": [
        "a sudden change of priorities after work is nearly done",
        "harsh criticism in front of others",
        "several urgent problems arriving at once",
        "a new way of working that you did not choose",
        "a setback that undoes a week of effort",
        "a tense situation where others are getting angry",
    ],
    "initiative_leadership": [
        "a problem that is nobody's job",
        "a team that is stuck and waiting for direction",
        "an improvement idea outside your formal role",
        "a group project with no clear leader",
        "a colleague who needs guidance that their manager is not giving",
        "a risk that others have noticed but nobody has acted on",
    ],
}

TIER_GUIDANCE: dict[str, str] = {
    "Foundational": (
        "Foundational / individual contributor: the situation is mainly about the person's own work and one "
        "or two close colleagues. The effective action is clear to someone with basic workplace judgment, "
        "but the less effective actions are still tempting."
    ),
    "CrossFunctional": (
        "Cross-functional / peer influence: the situation involves people in other teams or roles over whom "
        "the person has no authority. The effective action requires influencing peers and coordinating "
        "across boundaries."
    ),
    "Strategic": (
        "Strategic / ambiguous leadership: the situation is ambiguous, involves competing interests or "
        "pressure from more senior people, and has longer-term consequences. Several actions are defensible; "
        "the most effective one balances task, people and longer-term risk."
    ),
}

DRAFT_SYSTEM = f"""You are an industrial-organisational psychologist who writes construct-focused, \
context-independent situational judgment test (SJT) items, following implicit trait policy research \
(Motowidlo et al., 2006; 2016; Lievens & Motowidlo, 2016). Test takers will see the instruction: \
"{KNOWLEDGE_INSTRUCTION}"

SCENARIO RULES
- 70-110 words, second person ("you"), describing one realistic workplace tension.
- Context-independent: it must make equal sense to an engineer, an HR specialist, a crane operator \
or an accountant. No industry terms, tools, software, job titles beyond generic roles \
("your manager", "a colleague in another team"), and no numbers that need domain knowledge.
- No personal names, no gendered words; refer to people by role and use they/them.
- No idioms or culture-specific references. Plain English, short sentences (reading grade 9 or lower).
- A genuine dilemma: more than one action must look reasonable. Do not hint at the answer.
- End with the situation itself, not with a question.

OPTION RULES
- Exactly 4 actions, each ONE sentence of 18-26 words, each starting with an action verb \
("Ask", "Tell", "Wait", "Finish"...), all at the same level of detail and politeness.
- Every option includes a short reason clause ("so that...", "since...", "because..."), so that \
giving a reason is not a cue for any rank.
- Do not give the best option softening or virtue words ("calmly", "respectfully", "openly", \
"collaboratively") that the others lack.
- Rank 1, tag constructive: balances getting the task done, the relationship and fixing the root \
cause; takes ownership.
- Rank 2, tag tactical: fixes the immediate symptom or is reasonable but partial; misses the root \
cause, the other person's input or proactive ownership.
- Rank 3, tag avoidant / compliant / over_controlling / escalating_early: delays, goes along \
without question, takes over, or escalates before talking to the person.
- Rank 4, tag deflecting / aggressive / rule_bending / avoidant: erodes trust, shifts blame, \
confronts, or creates risk. It must still sound like something a stressed, reasonable employee \
might justify to themselves; never cartoonish, rude or obviously unethical on first reading.
- rationale: why the action sits at its rank, in terms of the construct.
- blindspot_if_overrated: what it shows if a test taker ranks this option too high (null for rank 1).
- blindspot_if_underrated: what it shows if a test taker ranks this option too low (null for rank 4).
"""

CRITIC_SYSTEM = """You are a sceptical psychometrician reviewing a draft situational judgment test item \
before expert review. Find every problem, then return a corrected item that keeps the same scenario \
idea and construct.

CHECK
1. Key defensibility: would most experienced managers in any industry agree which action is best \
and which is worst? If the key order is wrong, fix the intended ranks or the actions.
2. Cartoon villains: rank 3 and rank 4 must read as plausible choices a stressed employee could \
justify. Rewrite anything rude, lazy-sounding or obviously unethical on first reading.
3. Cues: the four options must be similar in length (within 20% of their average word count), \
structure, specificity and tone. Rank 1 must not be the longest, the most polite or the only one \
with a reason clause.
4. Context independence: remove industry terms, tools, acronyms, idioms, names and gendered words.
5. Construct fit: the dilemma must call on the target construct, not mainly on another one.
6. Readability: plain English, scenario at reading grade 9 or lower, 70-110 words.
7. Rank 1 is tagged constructive; ranks 2-4 use the non-constructive tags given in the brief.
List the problems you found (empty list if none) and return the revised item in full."""


def _brief(construct_id: str, tier: str, tension: str, avoid: Sequence[str]) -> str:
    construct = CONSTRUCTS[construct_id]
    anchors = "; ".join(f"{a.element_id} {a.name} ({a.domain})" for a in construct.anchors)
    levels = "\n".join(f"  - {level}: {text}" for level, text in construct.behavioral_anchors.items())
    lines = [
        f"Construct: {construct.name}",
        f"Definition: {construct.definition}",
        f"O*NET anchors: {anchors}",
        f"Behavioural levels:\n{levels}",
        f"Difficulty tier: {tier}. {TIER_GUIDANCE[tier]}",
        f"Tension: {tension}",
    ]
    if avoid:
        listed = "\n".join(f"  - {a}" for a in avoid)
        lines.append(f"Do not repeat these existing scenarios:\n{listed}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Gemini adapter
# ---------------------------------------------------------------------------
def gemini_llm(api_key: str, model: str = DEFAULT_MODEL, max_retries: int = 3) -> LLMCall:
    from google import genai
    from google.genai import types
    from google.genai.errors import ServerError

    client = genai.Client(api_key=api_key)

    def call(system: str, prompt: str, schema: type[BaseModel], temperature: float) -> str:
        for attempt in range(1, max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        temperature=temperature,
                        response_mime_type="application/json",
                        response_schema=schema,
                    ),
                )
                return response.text or ""
            except ServerError as e:
                if attempt == max_retries:
                    raise
                logger.warning("Gemini server error (attempt %d/%d), retrying: %s", attempt, max_retries, e)
                time.sleep(2 * attempt)
        return ""

    call.model_name = model  # type: ignore[attr-defined]
    return call


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
def _to_item(
    draft: DraftItem,
    construct_id: str,
    tier: str,
    item_number: int,
    letters: list[str],
    provenance: Provenance,
) -> SJTItem:
    """Map intended ranks to shuffled letters: letters[rank - 1] holds that rank."""
    ranks = sorted(o.intended_rank for o in draft.options)
    if ranks != [1, 2, 3, 4]:
        raise ValueError(f"intended ranks must be 1-4 once each, got {ranks}")
    code = CONSTRUCTS[construct_id].code
    return SJTItem(
        item_id=f"{code}-{TIER_CODES[tier]}-{item_number:03d}",
        construct_id=construct_id,
        tier=tier,
        tension_type=draft.tension_type,
        scenario=draft.scenario.strip(),
        instruction=KNOWLEDGE_INSTRUCTION,
        options=[
            {
                "option_id": letters[o.intended_rank - 1],
                "text": o.text.strip(),
                "key_rank": o.intended_rank,
                "behavior_tag": o.behavior_tag,
                "rationale": o.rationale,
                "blindspot_if_overrated": None if o.intended_rank == 1 else o.blindspot_if_overrated,
                "blindspot_if_underrated": None if o.intended_rank == 4 else o.blindspot_if_underrated,
            }
            for o in draft.options
        ],
        status="DRAFT",
        provenance=provenance,
    )


def _draft_from_item(item: SJTItem) -> dict:
    return {
        "tension_type": item.tension_type,
        "scenario": item.scenario,
        "options": [
            {
                "intended_rank": o.key_rank,
                "behavior_tag": o.behavior_tag,
                "text": o.text,
                "rationale": o.rationale,
                "blindspot_if_overrated": o.blindspot_if_overrated,
                "blindspot_if_underrated": o.blindspot_if_underrated,
            }
            for o in sorted(item.options, key=lambda o: o.key_rank)
        ],
    }


def _critic_prompt(brief: str, draft: dict, lint_errors: Sequence[str]) -> str:
    prompt = f"{brief}\n\nDraft item (JSON):\n{json.dumps(draft, indent=2)}"
    if lint_errors:
        listed = "\n".join(f"- {e}" for e in lint_errors)
        prompt += f"\n\nThe automated linter rejected this item. Fix every one of these:\n{listed}"
    return prompt


def generate_item(
    construct_id: ConstructId,
    tier: Tier,
    item_number: int,
    llm: LLMCall,
    tension: Optional[str] = None,
    rng: Optional[random.Random] = None,
    max_attempts: int = 3,
    avoid: Sequence[str] = (),
    model_name: Optional[str] = None,
) -> SJTItem:
    rng = rng or random.Random()
    tension = tension or rng.choice(TENSIONS[construct_id])
    brief = _brief(construct_id, tier, tension, avoid)
    model = model_name or getattr(llm, "model_name", None)

    current: Optional[dict] = None      # the draft the critic works on next
    lint_errors: list[str] = []
    last_item: Optional[SJTItem] = None
    critic_passes = 0

    for attempt in range(1, max_attempts + 1):
        try:
            if current is None:
                raw = llm(DRAFT_SYSTEM, f"{brief}\n\nWrite the item.", DraftItem, DRAFT_TEMPERATURE)
                current = DraftItem.model_validate_json(raw).model_dump()
            raw = llm(CRITIC_SYSTEM, _critic_prompt(brief, current, lint_errors), CriticReview, CRITIC_TEMPERATURE)
            review = CriticReview.model_validate_json(raw)
            critic_passes += 1
            if review.problems:
                logger.info("Critic found %d problem(s) in %s draft", len(review.problems), construct_id)
            letters = ["A", "B", "C", "D"]
            rng.shuffle(letters)
            provenance = Provenance(
                source="llm",
                model=model,
                prompt_version=PROMPT_VERSION,
                critic_passes=critic_passes,
                created_at=datetime.now(timezone.utc),
            )
            item = _to_item(review.revised, construct_id, tier, item_number, letters, provenance)
        except (ValidationError, ValueError) as e:
            logger.warning("Attempt %d/%d for %s %s: unusable response (%s)", attempt, max_attempts,
                           construct_id, tier, str(e)[:200])
            current, lint_errors = None, []
            continue

        last_item = apply_lint(item)
        if last_item.lint.passed:
            return last_item
        lint_errors = [f"{i.code}: {i.message}" for i in last_item.lint.issues if i.severity == "error"]
        current = _draft_from_item(last_item)
        logger.info("Attempt %d/%d for %s failed lint: %s", attempt, max_attempts, last_item.item_id, lint_errors)

    if last_item is None:
        raise RuntimeError(f"no usable item for {construct_id} {tier} after {max_attempts} attempts")
    return last_item
