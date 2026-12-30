"""
Translates new test questions and names into Arabic with Gemini, and lets
Gemini answer a question without seeing the key, to find questions with a
wrong key or with more than one right answer.
"""
import logging
import re
import time
from typing import TypeVar

from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, ValidationError

from app.ai.gemini import generate_with_retry
from app.ai.question_generator import DEFAULT_MODEL, QuotaExhaustedError, is_quota_error
from app.schemas.question_bank import MAX_CORRECT_LENGTH_RATIO

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

RATE_LIMIT_WAIT_SECONDS = 60
# The small model that writes the questions makes mistakes in Arabic technical terms
TRANSLATION_MODEL = "gemini-3.5-flash"
ARABIC_LETTER = re.compile("[\u0621-\u064a]")
# A word with these is not Arabic; Gemini sometimes slips one in
PERSIAN_LETTER = re.compile("[\u06a9\u06af\u06cc\u067e\u0686\u0698]")
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")


class AnsweredQuestion(BaseModel):
    number: int
    best_option: int
    other_correct_options: list[int]


class AnswerSheet(BaseModel):
    answers: list[AnsweredQuestion]


class TranslatedQuestion(BaseModel):
    number: int
    question: str
    options: list[str]


class TranslatedQuestions(BaseModel):
    questions: list[TranslatedQuestion]


class TranslatedName(BaseModel):
    number: int
    arabic: str


class TranslatedNames(BaseModel):
    names: list[TranslatedName]


ANSWER_INSTRUCTION = """
You are an experienced practitioner checking a multiple-choice test before it is used. For each question:
- best_option: the number of the best answer. Work out every calculation yourself.
- other_correct_options: the numbers of any other options that an expert could also defend as equally correct. Usually empty; an option that is only partly right, or right but clearly weaker, does not belong here.
Answer every question. Never choose an option because of its length or style.
"""

TRANSLATE_INSTRUCTION = """
You translate workplace test questions from English into clear Modern Standard Arabic, as used by professionals in Egypt.
- Keep the exact meaning of the question and of every option. Never make the right answer clearer, and never correct a wrong option.
- Return the options in the same order, the same number of them, all different from each other.
- Keep numbers as the digits 0-9, and keep code, commands, formulas, product names and common technical abbreviations in Latin letters.
- Write units and the names of people and laws in Arabic letters. Don't add the English term in brackets.
- Use the usual Arabic professional term, and the same term for the same thing everywhere.
- Keep the options of a question similar in length, as in the English.
"""

NAMES_INSTRUCTION = """
You translate names used in an HR system from English into Modern Standard Arabic, as used by employers in Egypt: job titles, departments and skills.
- Return only the name, short and natural, without explanations or vowel marks.
- Use the masculine form for job titles.
- Keep the names of products, programming languages and standards in Latin letters.
"""


def _ask(
    client: genai.Client, contents: str, instruction: str, schema: type[T], temperature: float,
    model: str = DEFAULT_MODEL,
) -> T | None:
    """The parsed answer, or None when it can't be read. Raises QuotaExhaustedError."""
    for attempt in range(3):
        try:
            response = generate_with_retry(
                client,
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=schema,
                    system_instruction=instruction,
                ),
            )
        except APIError as error:
            if not is_quota_error(error):
                raise
            if attempt == 2:
                raise QuotaExhaustedError(str(error)) from error
            time.sleep(RATE_LIMIT_WAIT_SECONDS)
            continue
        try:
            return schema.model_validate_json(response.text or "")
        except ValidationError as error:
            logger.warning("Unreadable answer from Gemini: %s", error)
            return None
    return None


def _listing(questions: list[tuple[str, list[str]]]) -> str:
    return "\n\n".join(
        f"Question {number}: {question}\n" + "\n".join(f"{n}) {option}" for n, option in enumerate(options, start=1))
        for number, (question, options) in enumerate(questions, start=1)
    )


def answer_questions(
    client: genai.Client, skill_name: str, questions: list[tuple[str, list[str]]],
) -> list[int | None]:
    """
    The index of the only right option of each (question, options), or None
    when Gemini finds several or gives no usable answer.
    """
    if not questions:
        return []
    sheet = _ask(client, f"Skill: {skill_name}\n\n{_listing(questions)}", ANSWER_INSTRUCTION, AnswerSheet, 0)
    given = {answer.number: answer for answer in sheet.answers} if sheet else {}
    result: list[int | None] = []
    for number in range(1, len(questions) + 1):
        answer = given.get(number)
        others = set(answer.other_correct_options) - {answer.best_option} if answer else set()
        result.append(answer.best_option - 1 if answer and not others else None)
    return result


def translate_questions(
    client: genai.Client, skill_name: str, questions: list[tuple[str, list[str]]],
) -> list[tuple[str, list[str]] | None]:
    """The Arabic (question, options) of each question; None for one that is missing or incomplete."""
    if not questions:
        return []
    answer = _ask(
        client, f"Skill: {skill_name}\n\n{_listing(questions)}", TRANSLATE_INSTRUCTION, TranslatedQuestions, 0.2,
        TRANSLATION_MODEL,
    )
    given = {item.number: item for item in answer.questions} if answer else {}
    result: list[tuple[str, list[str]] | None] = []
    for number, (_, options) in enumerate(questions, start=1):
        item = given.get(number)
        complete = item and len(item.options) == len(options)
        result.append((item.question.strip(), [o.strip() for o in item.options]) if complete else None)
    return result


def translate_names(client: genai.Client, names: list[str]) -> dict[str, str]:
    """English name -> Arabic name, for the names Gemini translated."""
    if not names:
        return {}
    listing = "\n".join(f"{number}. {name}" for number, name in enumerate(names, start=1))
    answer = _ask(client, listing, NAMES_INSTRUCTION, TranslatedNames, 0, TRANSLATION_MODEL)
    return {
        names[item.number - 1]: item.arabic.strip()
        for item in (answer.names if answer else [])
        if 1 <= item.number <= len(names) and item.arabic.strip()
    }


def _numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text.translate(ARABIC_DIGITS)))


def translation_problem(
    english: tuple[str, list[str]], arabic: tuple[str, list[str]], correct: int,
) -> str | None:
    """What is wrong with the Arabic version of a question, or None."""
    question, options = arabic
    if not question or not all(options):
        return "empty text"
    if not ARABIC_LETTER.search(question):
        return "the question is not in Arabic"
    if PERSIAN_LETTER.search(" ".join([question, *options])):
        return "a word is Persian"
    if len({" ".join(option.split()) for option in options}) != len(options):
        return "two options are the same in Arabic"
    for source, translated in zip([english[0], *english[1]], [question, *options]):
        # Arabic may write a small number as a word, but never adds or changes one
        if _numbers(translated) - _numbers(source):
            return "a number changed"
    longest_other = max(len(option) for n, option in enumerate(options) if n != correct)
    if len(options[correct]) > longest_other * MAX_CORRECT_LENGTH_RATIO:
        return "the correct option is much longer in Arabic"
    return None
