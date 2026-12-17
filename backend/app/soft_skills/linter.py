"""
Pre-flight psychometric and bias linter for SJT items (layer 1 of the
defensibility pipeline). Deterministic; runs on every item before SME review.

Errors fail the item (status LINT_FAILED, sent back for regeneration). Warnings
are recorded for the human reviewer but do not fail it.

English only: Flesch-Kincaid and the word lists assume English text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import combinations

import textstat

from app.soft_skills.schemas import LintIssue, LintReport, SJTItem

_WORD = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
# A closing sentence such as "You must decide how to handle this while keeping trust" cues the key
_CUE_ENDING = re.compile(
    r"\byou\s+(must|need\s+to|have\s+to|should)\s+(now\s+)?(decide|choose|handle|figure|find|work\s+out|determine|secure)\b"
    r"|\bwhat\s+(should|would|will)\s+you\b",
    re.IGNORECASE,
)

# Industry-specific terms that tie a scenario to one occupation
JARGON_TERMS: frozenset[str] = frozenset({
    # software / IT
    "api", "deploy", "deployment", "codebase", "code review", "pull request", "repository", "repo", "sprint",
    "scrum", "backlog", "bug", "debug", "server", "database", "sql", "production outage", "devops", "ticket queue",
    # finance / accounting
    "ledger", "accrual", "accruals", "reconciliation", "balance sheet", "ebitda", "p&l", "invoice", "payroll run",
    "general ledger", "audit trail",
    # health care
    "patients", "ward", "dosage", "diagnosis", "clinical", "nurse", "triage",
    # ports / logistics / manufacturing
    "vessel", "crane", "berth", "quay", "container terminal", "forklift", "shift supervisor", "assembly line",
    # sales / marketing
    "sales pipeline", "quota", "lead generation", "crm", "churn",
    # business shorthand
    "kpi", "kpis", "roi", "okr", "okrs", "sla", "slas",
})

GENDERED_TERMS: frozenset[str] = frozenset({
    "he", "she", "him", "her", "his", "hers", "himself", "herself",
    "chairman", "chairwoman", "businessman", "businesswoman", "salesman", "saleswoman", "foreman",
    "manpower", "mankind", "guys", "ladies", "gentlemen", "girls", "boys", "mr", "mrs", "ms", "sir", "madam",
})

# Idioms that non-native speakers or other cultures may not read as intended
IDIOMS: frozenset[str] = frozenset({
    "ballpark", "touch base", "low-hanging fruit", "move the needle", "ducks in a row", "ball in your court",
    "drop the ball", "dropped the ball", "out of left field", "home run", "step up to the plate",
    "back to square one", "piece of cake", "under the bus", "bite the bullet", "cut corners", "on the same page",
    "circle back", "outside the box", "elephant in the room", "rock the boat", "extra mile", "pass the buck",
    "red tape", "heads up", "call it a day", "under the weather", "raise the bar", "hit the ground running",
    "jump ship", "learning curve", "game changer", "slam dunk", "win-win",
})

# Capitalised words that are fine mid-sentence
PROPER_NOUN_ALLOWLIST: frozenset[str] = frozenset({
    "I", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
    "November", "December",
})

STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "the", "and", "or", "but", "to", "of", "in", "on", "for", "with", "at", "by", "from", "your",
    "you", "it", "is", "are", "be", "that", "this", "so", "as", "if", "then", "their", "they", "them", "not",
    "any", "all", "about", "will", "would", "can", "has", "have", "was", "were", "what", "who", "which",
})


@dataclass(frozen=True)
class LintConfig:
    scenario_min_words: int = 70
    scenario_max_words: int = 110
    option_parity: float = 0.20          # each option within ±20% of the mean option length
    scenario_max_grade: float = 10.0
    option_max_grade: float = 12.0
    option_max_grade_spread: float = 4.0  # warning only
    key_longest_margin: float = 0.10      # warning when rank-1 is longest by more than 10%
    duplicate_jaccard: float = 0.60
    extra_jargon: frozenset[str] = field(default_factory=frozenset)


DEFAULT_CONFIG = LintConfig()


def count_words(text: str) -> int:
    return len(_WORD.findall(text))


def _tokens(text: str) -> list[str]:
    return [w.lower().replace("’", "'") for w in _WORD.findall(text)]


def _content_tokens(text: str) -> set[str]:
    return {t for t in _tokens(text) if t not in STOPWORDS}


def _find_terms(text: str, terms: frozenset[str]) -> list[str]:
    tokens = _tokens(text)
    joined = " " + " ".join(tokens) + " "
    lowered = " " + text.lower().replace("’", "'") + " "
    found = []
    for term in sorted(terms):
        if "&" in term:  # the word pattern splits "p&l", so match it as text with word boundaries
            if re.search(rf"(?<![a-z]){re.escape(term)}(?![a-z])", lowered):
                found.append(term)
        elif " " in term or "-" in term:
            if f" {term} " in joined:
                found.append(term)
        elif term in tokens:
            found.append(term)
    return found


def _proper_nouns(text: str) -> list[str]:
    found = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        words = _WORD.findall(sentence)
        for word in words[1:]:
            if word[0].isupper() and not word.isupper() and word not in PROPER_NOUN_ALLOWLIST:
                found.append(word)
    return found


def _acronyms(text: str) -> list[str]:
    return [w for w in _WORD.findall(text) if len(w) >= 2 and w.isupper() and w.isalpha()]


def lint_item(item: SJTItem, config: LintConfig = DEFAULT_CONFIG) -> LintReport:
    issues: list[LintIssue] = []

    def error(code: str, message: str) -> None:
        issues.append(LintIssue(code=code, severity="error", message=message))

    def warning(code: str, message: str) -> None:
        issues.append(LintIssue(code=code, severity="warning", message=message))

    scenario_words = count_words(item.scenario)
    if not config.scenario_min_words <= scenario_words <= config.scenario_max_words:
        error(
            "SCENARIO_LENGTH",
            f"scenario has {scenario_words} words; allowed {config.scenario_min_words}-{config.scenario_max_words}",
        )

    sentences = [x for x in _SENTENCE_SPLIT.split(item.scenario.strip()) if x]
    if sentences and _CUE_ENDING.search(sentences[-1]):
        error("SCENARIO_CUE", f"scenario ends by telling the reader what to do or value: {sentences[-1]!r}")

    option_words = {o.option_id: count_words(o.text) for o in item.options}
    mean_words = sum(option_words.values()) / len(option_words)
    for option_id, words in option_words.items():
        if abs(words - mean_words) > config.option_parity * mean_words:
            error(
                "OPTION_LENGTH_PARITY",
                f"option {option_id} has {words} words; mean is {mean_words:.1f} (allowed ±{config.option_parity:.0%})",
            )

    key_option = next(o for o in item.options if o.key_rank == 1)
    others_max = max(w for o, w in option_words.items() if o != key_option.option_id)
    if option_words[key_option.option_id] > others_max * (1 + config.key_longest_margin):
        warning("KEY_LONGEST", f"the rank-1 option is the longest by more than {config.key_longest_margin:.0%}")

    scenario_grade = textstat.flesch_kincaid_grade(item.scenario)
    if scenario_grade > config.scenario_max_grade:
        error("READING_GRADE_SCENARIO", f"scenario reading grade {scenario_grade:.1f} > {config.scenario_max_grade}")
    option_grades = {o.option_id: textstat.flesch_kincaid_grade(o.text) for o in item.options}
    for option_id, grade in option_grades.items():
        if grade > config.option_max_grade:
            error("READING_GRADE_OPTION", f"option {option_id} reading grade {grade:.1f} > {config.option_max_grade}")
    spread = max(option_grades.values()) - min(option_grades.values())
    if spread > config.option_max_grade_spread:
        warning("OPTION_GRADE_SPREAD", f"option reading grades differ by {spread:.1f} grades")

    texts = {"scenario": item.scenario, **{f"option {o.option_id}": o.text for o in item.options}}
    jargon = JARGON_TERMS | config.extra_jargon
    for where, text in texts.items():
        if hits := _find_terms(text, jargon):
            error("JARGON", f"{where}: industry-specific terms {hits}")
        if hits := _find_terms(text, GENDERED_TERMS):
            error("GENDERED_LANGUAGE", f"{where}: gendered words {hits}; use roles and they/them")
        if hits := _find_terms(text, IDIOMS):
            error("IDIOM", f"{where}: idioms {hits}")
        if hits := _proper_nouns(text):
            warning("PROPER_NOUN", f"{where}: possible personal or place names {hits}")
        if hits := _acronyms(text):
            warning("ACRONYM", f"{where}: acronyms {hits} may be jargon")

    for a, b in combinations(item.options, 2):
        ta, tb = _content_tokens(a.text), _content_tokens(b.text)
        if ta and tb:
            jaccard = len(ta & tb) / len(ta | tb)
            if jaccard >= config.duplicate_jaccard:
                error(
                    "DUPLICATE_OPTIONS",
                    f"options {a.option_id} and {b.option_id} are too similar (Jaccard {jaccard:.2f})",
                )

    metrics = {
        "scenario_words": float(scenario_words),
        "scenario_grade": round(scenario_grade, 2),
        "option_words_mean": round(mean_words, 2),
        "option_grade_spread": round(spread, 2),
        **{f"option_{o}_words": float(w) for o, w in option_words.items()},
    }
    return LintReport(passed=not any(i.severity == "error" for i in issues), issues=issues, metrics=metrics)


def apply_lint(item: SJTItem, config: LintConfig = DEFAULT_CONFIG) -> SJTItem:
    """Return a copy with the lint report attached; draft-stage items get LINT_PASSED or LINT_FAILED."""
    report = lint_item(item, config)
    update: dict = {"lint": report}
    if item.status in ("DRAFT", "LINT_FAILED", "LINT_PASSED"):
        update["status"] = "LINT_PASSED" if report.passed else "LINT_FAILED"
    return item.model_copy(update=update)
