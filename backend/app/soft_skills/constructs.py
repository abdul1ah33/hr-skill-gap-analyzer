"""
The 8 universal soft-skill constructs, anchored to the O*NET Content Model.

Skills Element IDs (2.A.*, 2.B.*) are checked against the O*NET Skills files and
Work Styles IDs (1.D.*) against the revised Work Styles taxonomy of O*NET 30.1+
(checked against the O*NET 31.1 Content Model Reference). The pre-2025 1.C.* codes
no longer exist.

`level_elements` are the elements whose O*NET ratings give the required level for a
position: Level (LV, 0-7) for Skills, Work Styles Impact (WI, -3 to +3) for Work
Styles. Every construct uses all of its anchors. An occupation with no rating for
any of a construct's elements falls back to the proxy rule in required_levels.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ConstructId = Literal[
    "listening_perceptiveness",
    "collaboration",
    "conflict_negotiation",
    "problem_solving_judgment",
    "dependability",
    "integrity",
    "composure_adaptability",
    "initiative_leadership",
]

Proficiency = Literal["Beginner", "Intermediate", "Advanced"]
Tier = Literal["Foundational", "CrossFunctional", "Strategic"]

PROFICIENCY_ORDER: tuple[Proficiency, ...] = ("Beginner", "Intermediate", "Advanced")
TIER_CODES: dict[str, str] = {"Foundational": "F", "CrossFunctional": "C", "Strategic": "S"}


@dataclass(frozen=True)
class OnetElement:
    element_id: str
    name: str
    domain: Literal["Skill", "Work Style"]


@dataclass(frozen=True)
class Construct:
    id: ConstructId
    code: str
    name: str
    definition: str
    anchors: tuple[OnetElement, ...]
    level_elements: tuple[str, ...]
    behavioral_anchors: dict[str, str] = field(hash=False)


def _skill(element_id: str, name: str) -> OnetElement:
    return OnetElement(element_id, name, "Skill")


def _style(element_id: str, name: str) -> OnetElement:
    return OnetElement(element_id, name, "Work Style")


_CONSTRUCT_LIST: tuple[Construct, ...] = (
    Construct(
        id="listening_perceptiveness",
        code="LSP",
        name="Listening & Social Perceptiveness",
        definition=(
            "Giving full attention to what others say and noticing their reactions, concerns and motives, "
            "then using that understanding to respond well."
        ),
        anchors=(_skill("2.A.1.b", "Active Listening"), _skill("2.B.1.a", "Social Perceptiveness")),
        level_elements=("2.A.1.b", "2.B.1.a"),
        behavioral_anchors={
            "Beginner": "Hears the content of what is said but misses emotion, concerns and motives.",
            "Intermediate": "Checks understanding and reads the other person's concerns before responding.",
            "Advanced": "Surfaces unspoken concerns and adapts the approach to what people actually need.",
        },
    ),
    Construct(
        id="collaboration",
        code="COL",
        name="Collaboration & Coordination",
        definition=(
            "Working cooperatively with others and adjusting one's actions to theirs so that shared work "
            "moves forward."
        ),
        anchors=(_style("1.D.2.d", "Cooperation"), _skill("2.B.1.b", "Coordination")),
        level_elements=("1.D.2.d", "2.B.1.b"),
        behavioral_anchors={
            "Beginner": "Does their own part and hands it off without checking how it fits.",
            "Intermediate": "Aligns timing with peers and closes loose ends on shared work.",
            "Advanced": "Builds shared plans across people and groups with competing goals.",
        },
    ),
    Construct(
        id="conflict_negotiation",
        code="CNG",
        name="Conflict & Negotiation",
        definition=(
            "Dealing with disagreement directly and fairly, persuading with reasons and reconciling "
            "differences into workable agreements."
        ),
        anchors=(_skill("2.B.1.d", "Negotiation"), _skill("2.B.1.c", "Persuasion")),
        level_elements=("2.B.1.d", "2.B.1.c"),
        behavioral_anchors={
            "Beginner": "Avoids disagreement or gives in to keep the peace.",
            "Intermediate": "Addresses disagreement directly and fairly, using reasons rather than pressure.",
            "Advanced": "Turns conflict into agreements both sides accept and keep to.",
        },
    ),
    Construct(
        id="problem_solving_judgment",
        code="PSJ",
        name="Problem Solving & Judgment",
        definition=(
            "Defining problems, gathering relevant information, weighing the costs and benefits of options "
            "and choosing a sound course of action."
        ),
        anchors=(
            _skill("2.B.2.i", "Complex Problem Solving"),
            _skill("2.B.4.e", "Judgment and Decision Making"),
            _skill("2.A.2.a", "Critical Thinking"),
        ),
        level_elements=("2.B.2.i", "2.B.4.e", "2.A.2.a"),
        behavioral_anchors={
            "Beginner": "Fixes the visible symptom without checking the cause.",
            "Intermediate": "Gathers information and weighs options before deciding.",
            "Advanced": "Decides soundly under uncertainty and fixes the system behind the problem.",
        },
    ),
    Construct(
        id="dependability",
        code="DEP",
        name="Dependability & Accountability",
        definition=(
            "Being reliable and responsible in fulfilling obligations, managing one's time and owning "
            "the outcome when things slip."
        ),
        anchors=(_style("1.D.3.c", "Dependability"), _skill("2.B.5.a", "Time Management")),
        level_elements=("1.D.3.c", "2.B.5.a"),
        behavioral_anchors={
            "Beginner": "Keeps commitments when it is easy to do so.",
            "Intermediate": "Warns early when a commitment is at risk and renegotiates it.",
            "Advanced": "Owns misses openly and repairs the process that caused them.",
        },
    ),
    Construct(
        id="integrity",
        code="INT",
        name="Integrity & Ethical Judgment",
        definition="Being honest and ethical, and holding to standards when there is pressure to bend them.",
        anchors=(_style("1.D.3.d", "Integrity"),),
        level_elements=("1.D.3.d",),
        behavioral_anchors={
            "Beginner": "Follows explicit rules but does not notice grey areas.",
            "Intermediate": "Spots grey areas and raises them instead of quietly going along.",
            "Advanced": "Holds the standard under pressure from senior people and helps others do the same.",
        },
    ),
    Construct(
        id="composure_adaptability",
        code="CAD",
        name="Composure & Adaptability",
        definition=(
            "Keeping emotions in check and staying effective under pressure, setbacks and change, "
            "including adjusting plans when circumstances shift."
        ),
        anchors=(
            _style("1.D.4.b", "Self-Control"),
            _style("1.D.4.a", "Stress Tolerance"),
            _style("1.D.1.f", "Adaptability"),
        ),
        level_elements=("1.D.4.b", "1.D.4.a", "1.D.1.f"),
        behavioral_anchors={
            "Beginner": "Reacts to the pressure of the moment.",
            "Intermediate": "Stays steady and re-plans when things change.",
            "Advanced": "Steadies others and leads the team through change.",
        },
    ),
    Construct(
        id="initiative_leadership",
        code="ILD",
        name="Initiative & Leadership",
        definition=(
            "Taking on responsibilities and challenges without being asked, and offering direction "
            "that others choose to follow."
        ),
        anchors=(_style("1.D.1.e", "Initiative"), _style("1.D.1.i", "Leadership Orientation")),
        level_elements=("1.D.1.e", "1.D.1.i"),
        behavioral_anchors={
            "Beginner": "Waits for direction before acting.",
            "Intermediate": "Takes on unowned problems within their own scope.",
            "Advanced": "Mobilises others toward a goal without formal authority.",
        },
    ),
)

CONSTRUCTS: dict[str, Construct] = {c.id: c for c in _CONSTRUCT_LIST}
CONSTRUCT_BY_CODE: dict[str, Construct] = {c.code: c for c in _CONSTRUCT_LIST}

# Every O*NET element whose ratings the engine needs
LEVEL_ELEMENT_IDS: tuple[str, ...] = tuple(
    sorted({eid for c in _CONSTRUCT_LIST for eid in c.level_elements})
)

# The O*NET scale read for each element: Level for Skills, Work Styles Impact for Work Styles
ELEMENT_SCALES: dict[str, str] = {
    a.element_id: ("LV" if a.domain == "Skill" else "WI") for c in _CONSTRUCT_LIST for a in c.anchors
}
