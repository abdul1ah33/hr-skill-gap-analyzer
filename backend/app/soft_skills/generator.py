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
import re
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, ValidationError

from app.soft_skills.bank import GOLDEN_PATH, load_bank
from app.soft_skills.constructs import CONSTRUCTS, TIER_CODES, ConstructId, Tier
from app.soft_skills.linter import apply_lint
from app.soft_skills.schemas import KNOWLEDGE_INSTRUCTION, BehaviorTag, Provenance, SJTItem

logger = logging.getLogger(__name__)

PROMPT_VERSION = "sjt-gen-2026-12-17.v3"
# Item quality depends on the model; flash-lite produced indefensible keys in the golden-item review
DEFAULT_MODEL = "gemini-3.5-flash"
# Tried in order by the bank builder: the next model takes over when one is unavailable or out of quota
DEFAULT_MODELS = ("gemini-3.5-flash", "gemini-3.8-flash", "gemini-3-flash-preview")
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
    key_check: str = Field(
        ...,
        description=(
            "For each adjacent pair (1 vs 2, 2 vs 3, 3 vs 4): could an experienced manager argue the lower-ranked "
            "action is better? Answer for each pair with a reason."
        ),
    )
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
- End with the situation itself: no question and no closing sentence such as "You must decide how \
to handle this" or "You need to keep trust", which tells the reader what to value.
- Do not use words in the scenario that point to the best action (trust, transparency, fairness...).

OPTION RULES
- Exactly 4 actions, each ONE sentence of 18-26 words, each starting with an action verb \
("Ask", "Tell", "Wait", "Finish"...), all at the same level of detail and politeness.
- Each action is a DIFFERENT strategy. Never two ways of doing the same thing (for example two \
ways of staying silent).
- Plain words: mostly one- and two-syllable words; avoid abstract nouns such as transparency, \
responsibility, accountability, collaboration, communication.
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
- Order by effect on the target construct and on the organisation. An action that breaks a rule, \
hides a problem or creates risk always ranks below one that is merely slow, over-cautious or \
escalates too early. Asking the right person for guidance is usually reasonable, not the worst choice.
- rationale: why the action sits at its rank, in terms of the construct.
- blindspot_if_overrated: what it shows if a test taker ranks this option too high (null for rank 1).
- blindspot_if_underrated: what it shows if a test taker ranks this option too low (null for rank 4).
"""

CRITIC_SYSTEM = """You are a sceptical psychometrician reviewing a draft situational judgment test item \
before expert review. Find every problem, then return a corrected item that keeps the same scenario \
idea and construct.

CHECK
1. Key defensibility: imagine five experienced managers from different industries ranking the \
actions. For each adjacent pair (1 vs 2, 2 vs 3, 3 vs 4) say whether they would agree with the order. \
If a pair is arguable, rewrite the actions so the order is clear (do not only swap the ranks). An \
action that breaks a rule, hides a problem or creates risk must rank below one that is merely slow, \
over-cautious or escalates too early. No two actions may be the same strategy.
2. Cartoon villains: rank 3 and rank 4 must read as plausible choices a stressed employee could \
justify. Rewrite anything rude, lazy-sounding or obviously unethical on first reading.
3. Cues: the four options must be similar in length (within 20% of their average word count), \
structure, specificity and tone. Rank 1 must not be the longest, the most polite or the only one \
with a reason clause.
4. Context independence: remove industry terms, tools, acronyms, idioms, names and gendered words.
5. Construct fit: the dilemma must call on the target construct, not mainly on another one.
6. Readability: plain English, mostly one- and two-syllable words, scenario at reading grade 9 or \
lower and 70-110 words; each action one sentence of 18-26 words.
8. The scenario must not cue the answer: no closing "You must decide..." sentence and no value words \
(trust, fairness, transparency) that the best action echoes.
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
class GenerationStopped(RuntimeError):
    """Generation cannot continue for now; a resumable batch run should stop and be re-run later."""


class QuotaExhausted(GenerationStopped):
    """The Gemini quota is used up (daily limit, or per-minute limit still hit after retries)."""


class ServiceUnavailable(GenerationStopped):
    """Gemini kept returning server errors (500/503/504) after all retries."""


class FallbackLLM:
    """
    Tries a list of LLM calls in order. When the current one raises GenerationStopped
    (quota used up, or service unavailable after its own retries) the next one takes
    over for the rest of the run; when the last one stops, the error is raised.
    """

    def __init__(self, calls: Sequence[LLMCall]):
        if not calls:
            raise ValueError("FallbackLLM needs at least one call")
        self.calls = list(calls)
        self.index = 0

    @property
    def model_name(self) -> Optional[str]:
        return getattr(self.calls[self.index], "model_name", None)

    def __call__(self, system: str, prompt: str, schema: type[BaseModel], temperature: float) -> str:
        while True:
            try:
                return self.calls[self.index](system, prompt, schema, temperature)
            except GenerationStopped as e:
                if self.index + 1 >= len(self.calls):
                    raise
                logger.warning("%s stopped (%s); switching to the next model", self.model_name, str(e)[:120])
                self.index += 1


_RETRY_IN = re.compile(r"retry in ([0-9.]+)s", re.IGNORECASE)


def gemini_llm(
    api_key: str,
    model: str = DEFAULT_MODEL,
    max_retries: int = 5,
    min_interval: float = 4.2,
    max_rate_limit_waits: int = 6,
    request_timeout: float = 120.0,
    thinking_level: Optional[str] = None,
) -> LLMCall:
    """
    Gemini adapter. Calls are spaced at least min_interval seconds apart (the free
    tier allows 15 requests per minute). On a 429 the call waits for the delay the
    server suggests and retries; a daily quota, or repeated 429s, raise QuotaExhausted.
    """
    from google import genai
    from google.genai import types
    import httpx
    from google.genai.errors import ClientError, ServerError

    # Without a timeout a stalled request blocks the run forever
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=int(request_timeout * 1000)))
    thinking = types.ThinkingConfig(thinking_level=thinking_level) if thinking_level else None
    last_call = [0.0]

    def call(system: str, prompt: str, schema: type[BaseModel], temperature: float) -> str:
        server_errors = rate_waits = 0
        while True:
            wait = last_call[0] + min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            last_call[0] = time.monotonic()
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        temperature=temperature,
                        response_mime_type="application/json",
                        response_schema=schema,
                        thinking_config=thinking,
                    ),
                )
                return response.text or ""
            # 500 / 503 high demand / 504 deadline, or our own request timeout / dropped connection
            except (ServerError, httpx.TimeoutException, httpx.TransportError) as e:
                server_errors += 1
                if server_errors >= max_retries:
                    raise ServiceUnavailable(f"Gemini {model} unavailable after {max_retries} tries: {e}") from e
                delay = min(120.0, 10.0 * 2 ** (server_errors - 1))
                logger.warning("Gemini server error (%d/%d), retrying in %.0f s: %s",
                               server_errors, max_retries, delay, str(e)[:120])
                time.sleep(delay)
            except ClientError as e:
                if getattr(e, "code", None) != 429:
                    raise
                message = str(e)
                if "PerDay" in message or "per day" in message.lower():
                    raise QuotaExhausted(f"Gemini daily quota exhausted for {model}") from e
                rate_waits += 1
                if rate_waits > max_rate_limit_waits:
                    raise QuotaExhausted(f"Gemini rate limit still hit after {max_rate_limit_waits} waits") from e
                match = _RETRY_IN.search(message)
                delay = float(match.group(1)) + 1 if match else 20.0
                logger.warning("Gemini rate limit, waiting %.0f s (%d/%d)", delay, rate_waits, max_rate_limit_waits)
                time.sleep(delay)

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


def _example_block(construct_id: str) -> str:
    """One reviewed golden item, from another construct, as a worked example of the standard."""
    try:
        golden = [i for i in load_bank(GOLDEN_PATH) if i.construct_id != construct_id]
    except (OSError, ValueError):
        return ""
    if not golden:
        return ""
    example = golden[sum(map(ord, construct_id)) % len(golden)]
    return (
        "\n\nA reviewed example of the required quality, for a DIFFERENT construct (match its style, length "
        "and subtlety; do not copy its situation):\n" + json.dumps(_draft_from_item(example), indent=2)
    )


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
    current: Optional[dict] = None      # the draft the critic works on next
    lint_errors: list[str] = []
    last_item: Optional[SJTItem] = None
    critic_passes = 0

    for attempt in range(1, max_attempts + 1):
        try:
            if current is None:
                prompt = f"{brief}{_example_block(construct_id)}\n\nWrite the item."
                raw = llm(DRAFT_SYSTEM, prompt, DraftItem, DRAFT_TEMPERATURE)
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
                # read late: a fallback chain may have switched model during the item
                model=model_name or getattr(llm, "model_name", None),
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
