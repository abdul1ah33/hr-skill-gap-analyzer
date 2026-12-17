import pytest

from app.soft_skills.linter import apply_lint, count_words, lint_item

from .helpers import CLEAN_ITEM, item_dict, make_item

pytestmark = pytest.mark.unit


def codes(report, severity=None):
    return {i.code for i in report.issues if severity is None or i.severity == severity}


def with_option_text(option_index: int, text: str):
    data = item_dict()
    data["options"][option_index]["text"] = text
    return make_item(**{k: v for k, v in data.items()})


def test_clean_item_passes():
    report = lint_item(make_item())
    assert report.passed, report.issues
    assert codes(report, "error") == set()
    assert report.metrics["scenario_words"] == 80


def test_count_words_handles_apostrophes_hyphens_numbers():
    assert count_words("don't follow-up 3 days") == 4
    assert count_words("your colleague’s part") == 3


def test_short_scenario_fails():
    report = lint_item(make_item(scenario=" ".join(["word"] * 60) + "."))
    assert not report.passed
    assert "SCENARIO_LENGTH" in codes(report, "error")


def test_long_scenario_fails():
    report = lint_item(make_item(scenario=" ".join(["word"] * 120) + "."))
    assert "SCENARIO_LENGTH" in codes(report, "error")


def test_option_length_parity():
    long_text = CLEAN_ITEM["options"][2]["text"] + " Then send a short note to the whole team about it."
    report = lint_item(with_option_text(2, long_text))
    assert not report.passed
    assert "OPTION_LENGTH_PARITY" in codes(report, "error")


def test_key_option_longest_is_a_warning():
    longer = CLEAN_ITEM["options"][0]["text"].replace("Call your colleague today,", "Call your colleague directly today,")
    longer = longer.replace("agree together on a plan", "calmly agree together on a clear plan")
    report = lint_item(with_option_text(0, longer))
    assert "KEY_LONGEST" in codes(report, "warning")


@pytest.mark.parametrize("word", ["he", "She", "chairman", "guys"])
def test_gendered_language(word):
    scenario = CLEAN_ITEM["scenario"].replace("Your colleague has seemed busy", f"Your colleague says {word} seemed busy")
    report = lint_item(make_item(scenario=scenario))
    assert "GENDERED_LANGUAGE" in codes(report, "error")


def test_jargon_flagged():
    scenario = CLEAN_ITEM["scenario"].replace("on a joint project", "to deploy the API")
    report = lint_item(make_item(scenario=scenario))
    assert "JARGON" in codes(report, "error")


def test_idiom_flagged():
    text = CLEAN_ITEM["options"][1]["text"].replace("Finish your own part early", "Give a ballpark estimate early")
    report = lint_item(with_option_text(1, text))
    assert "IDIOM" in codes(report, "error")


def test_personal_name_is_a_warning():
    scenario = CLEAN_ITEM["scenario"].replace("Your manager has asked", "Your manager, Sarah, has asked")
    report = lint_item(make_item(scenario=scenario))
    assert "PROPER_NOUN" in codes(report, "warning")


def test_near_duplicate_options():
    report = lint_item(with_option_text(1, CLEAN_ITEM["options"][0]["text"].replace("today", "now")))
    assert "DUPLICATE_OPTIONS" in codes(report, "error")


def test_reading_grade_of_scenario():
    hard = (
        "Notwithstanding organisational considerations, interdepartmental communication deficiencies "
        "necessitate comprehensive reconsideration of collaborative responsibilities, particularly regarding "
        "accountability, prioritisation, documentation and institutional expectations surrounding "
        "deliverables, notwithstanding considerable organisational, operational and interpersonal "
        "complications accumulating continuously throughout extraordinarily complicated "
        "multidisciplinary, international, intergovernmental partnerships, consequently undermining "
        "confidence, credibility, effectiveness and sustainability."
    ) * 1
    report = lint_item(make_item(scenario=hard))
    assert "READING_GRADE_SCENARIO" in codes(report, "error")


def test_apply_lint_sets_status():
    draft = make_item(status="DRAFT")
    assert apply_lint(draft).status == "LINT_PASSED"
    bad = make_item(status="DRAFT", scenario="Too short.")
    linted = apply_lint(bad)
    assert linted.status == "LINT_FAILED"
    assert linted.lint is not None and not linted.lint.passed
    validated = make_item(status="SME_VALIDATED")
    assert apply_lint(validated).status == "SME_VALIDATED"


def test_common_words_are_not_false_positives():
    scenario = CLEAN_ITEM["scenario"].replace(
        "Your own part is almost done.",
        "You do not want to miss the date, so you try to be patient with the pipeline of work.",
    )
    report = lint_item(make_item(scenario=scenario))
    assert codes(report) & {"JARGON", "GENDERED_LANGUAGE", "IDIOM"} == set()


def test_multi_word_terms_match_whole_words_only():
    from app.soft_skills.linter import IDIOMS, JARGON_TERMS, _find_terms

    assert _find_terms("The heads updated the plan.", IDIOMS) == []
    assert _find_terms("Give them a heads up today.", IDIOMS) == ["heads up"]
    assert _find_terms("Check the P&L before Friday.", JARGON_TERMS) == ["p&l"]


@pytest.mark.parametrize("ending", [
    "You must decide how to handle this mistake while keeping trust.",
    "You need to secure a workable outcome before the week begins.",
    "What should you do?",
])
def test_cueing_last_sentence_flagged(ending):
    report = lint_item(make_item(scenario=CLEAN_ITEM["scenario"] + " " + ending))
    assert "SCENARIO_CUE" in codes(report, "error")
