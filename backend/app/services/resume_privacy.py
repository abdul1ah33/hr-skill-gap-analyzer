"""
Keeps personal details in a resume away from the AI.

The contact details are found here, on our own server, and confirmed by HR.
Before the text goes to the AI they are replaced by placeholders such as
[NAME]; the AI only needs the work history, education and skills.

This removes what can be recognised. An employer, job title and dates
together can still point to a person, which is why HR can see the text first.
"""
from __future__ import annotations

import re

from pydantic import BaseModel

ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
# Above this share of Arabic letters it is an Arabic resume
MAX_ARABIC_SHARE = 0.2

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+[ \t]?@[ \t]?[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
LINK = re.compile(
    r"(?:https?://|www\.)\S+"
    r"|\b(?:[a-z]{2,3}\.)?(?:linkedin|github|gitlab|facebook|fb|instagram|twitter|x|behance|dribbble|medium|kaggle"
    r"|stackoverflow|t|wa)\.(?:com|net|org|me)/\S+"
    r"|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|io|me|dev|eg|info)/\S+",
    re.IGNORECASE,
)
# Egyptian national ID: century, birth date, governorate and serial number
NATIONAL_ID = re.compile(r"(?<!\d)[23]\d{13}(?!\d)")
NUMBER = re.compile(r"(?<![\w.,/])\+?\(?\d(?:[ \t().-]{0,3}\d){7,14}(?![\w/])")
EGYPTIAN_MOBILE = re.compile(r"(?:(?:00)?20|0)?1[0125]\d{8}")
YEAR = re.compile(r"(?:19|20)\d\d")

# "Label: value", at the start of a line or after a separator
LABELS = (
    r"full name|name|first name|last name|surname|(?:home |current |permanent |mailing )?address|residence"
    r"|date of birth|birth ?date|d\.?o\.?b\.?|born|place of birth|birth ?place|age|gender|sex|nationality|religion"
    r"|marital status|social status|military (?:status|service)|national id(?: number)?|id (?:no|number)|passport(?: no| number)?"
)
# Not phone labels: "Mobile: Flutter" is a skill, and numbers are found by themselves
ACCOUNTS = r"linkedin|github|skype|telegram"
LABELLED = re.compile(rf"(^|[|•·;]\s*|\n[ \t]*)({LABELS}|{ACCOUNTS})[ \t]*\.?[ \t]*([:|])[ \t]*([^\n|•·;]*)", re.IGNORECASE)
# The label alone on its line, with the value on the next one
LABEL_LINE = re.compile(rf"^[ \t]*({LABELS})[ \t]*:?[ \t]*\n[ \t]*([^\n]+)", re.IGNORECASE | re.MULTILINE)
STREET = re.compile(
    r"\b(?:street|st|road|rd|avenue|ave|building|bldg|apartment|apt|flat|floor|district|block|villa|p\.?o\.? box)\b\.?",
    re.IGNORECASE,
)

SECTIONS = (
    "summary", "professional summary", "profile", "objective", "career objective", "about", "about me", "experience",
    "work experience", "professional experience", "employment", "employment history", "work history", "education",
    "skills", "technical skills", "soft skills", "certifications", "certificates", "courses", "training", "projects",
    "languages", "interests", "hobbies", "achievements", "awards", "volunteering", "publications", "additional information",
)
REFERENCES = ("references", "referees", "reference")

# Words that show that a line at the top is a job title or heading, not a name
NOT_A_NAME = set(
    "curriculum vitae resume cv page contact information details personal data engineer engineering developer manager "
    "officer specialist analyst accountant assistant director supervisor technician electrician mechanic operator "
    "driver teacher trainer nurse doctor designer consultant coordinator administrator secretary clerk head lead leader "
    "senior junior intern student graduate fresh software hardware data network web mobile full stack backend frontend "
    "human resources hr sales marketing finance financial it ai machine learning civil electrical mechanical "
    "port marine logistics warehouse safety security quality project product business customer service university "
    "faculty bachelor master science arts street road city egypt cairo alexandria giza port said suez and of the for in "
    "at with".split()
) | {word for section in SECTIONS for word in section.split()}

NAME_LINE = re.compile(r"[^\W\d_][^\W\d_.'-]*(?:['.-][^\W\d_]*)*(?:[ \t]+[^\W\d_][\w.'-]*){1,4}")
TITLE = re.compile(r"^(?:(?:mr|mrs|ms|miss|dr|prof|eng|engr|capt|captain)\b\.?\s*)+", re.IGNORECASE)
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec"}


class ContactDetails(BaseModel):
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""


def is_arabic_resume(text: str) -> bool:
    letters = sum(char.isalpha() for char in text)
    return letters > 0 and len(ARABIC.findall(text)) / letters > MAX_ARABIC_SHARE


# ==========================================
# Finding
# ==========================================
def find_contact_details(text: str) -> ContactDetails:
    """What HR sees as a suggestion; anything not found is left empty."""
    email = EMAIL.search(text)
    phone = next((m.group() for m in NUMBER.finditer(text) if _is_phone(m.group())), "")
    email_address = re.sub(r"\s", "", email.group()) if email else ""
    first, _, last = _find_name(text, email_address).partition(" ")
    return ContactDetails(first_name=first, last_name=last, email=email_address, phone=" ".join(phone.split()))


def _is_phone(number: str) -> bool:
    digits = re.sub(r"\D", "", number)
    if number.startswith("+") or EGYPTIAN_MOBILE.fullmatch(digits):
        return True
    # "2018 - 2022" or "01.2019 - 03.2021" are periods, not phone numbers
    return not any(YEAR.fullmatch(group) for group in re.findall(r"\d+", number))


def _find_name(text: str, email: str) -> str:
    labelled = re.search(r"(?:^|\n)[ \t]*(?:full )?name[ \t]*[:|][ \t]*([^\n|]+)", text, re.IGNORECASE)
    if labelled and (name := _as_name(labelled.group(1))):
        return name

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    candidates = _names_in(lines[:8])
    # In a two-column resume the side column can come before the name. Further
    # down only a name that is also in the email address is trusted.
    candidates += [name for name in _names_in(lines[8:]) if _in_email(name, email)]
    # The best match with the email address, otherwise the first
    return max(candidates, key=lambda name: _in_email(name, email), default="")


def _names_in(lines: list[str]) -> list[str]:
    # A first name alone on its line, with the rest of the name below it
    parts = [f"{a} {b}" for a, b in zip(lines, lines[1:]) if " " not in a]
    parts += [part.strip(" ,") for line in lines for part in re.split(r"[|•·,]| - ", line)]
    return [name for part in parts if (name := _as_name(part))]


def _in_email(name: str, email: str) -> int:
    """How many words of the name are in the email address."""
    local = email.split("@")[0].lower()
    return sum(len(word) > 2 and word.lower() in local for word in name.split())


def _as_name(text: str) -> str:
    """The text as a name, or empty when it doesn't look like one."""
    text = TITLE.sub("", " ".join(text.split()))
    if not NAME_LINE.fullmatch(text) or ARABIC.search(text):
        return ""
    words = text.split()
    if any(word.lower().strip(".") in NOT_A_NAME for word in words) or not all(word[0].isupper() for word in words):
        return ""
    return " ".join(word.capitalize() if word.isupper() and len(word) > 2 else word for word in words)


# ==========================================
# Hiding
# ==========================================
def hide_personal_details(
    text: str, first_name: str, last_name: str, also_hide: list[str] | None = None, known: list[str] | None = None,
) -> str:
    """
    The text for the AI. `also_hide` are HR's own words; `known` are details
    we have, for when they are written in a way the patterns don't recognise.
    """
    # Often the same name again, and an English resume doesn't need it
    text = re.sub(rf"{ARABIC.pattern}+(?:[^\S\n]*{ARABIC.pattern}+)*", "[ARABIC TEXT]", text)
    text = _hide_phrases(text, also_hide)
    text = _hide_references(text)
    text = EMAIL.sub("[EMAIL]", text)
    text = LINK.sub("[LINK]", text)
    text = NATIONAL_ID.sub("[ID]", text)
    text = NUMBER.sub(lambda m: "[PHONE]" if _is_phone(m.group()) else m.group(), text)
    # Twice: a value ends where the next label on the same line begins
    for _ in range(2):
        text = LABELLED.sub(_hide_value, text)
    text = LABEL_LINE.sub(lambda m: m.group() if _is_heading(m.group(2)) else f"{m.group(1)}\n[HIDDEN]", text)
    text = _hide_name(text, first_name, last_name)
    return _hide_address(_hide_phrases(text, known))


def _hide_phrases(text: str, phrases: list[str] | None) -> str:
    for phrase in sorted(filter(None, (p.strip() for p in phrases or [])), key=len, reverse=True):
        words = r"\s+".join(re.escape(word) for word in phrase.split())
        text = re.sub(rf"(?<!\w){words}(?!\w)", "[HIDDEN]", text, flags=re.IGNORECASE)
    return text


def _hide_value(match: re.Match) -> str:
    before, label, separator, value = match.groups()
    if not value.strip() or re.fullmatch(r"\[[A-Z ]+\]", value.strip()):
        return match.group()
    return f"{before}{label}{separator} [HIDDEN]"


def _is_heading(line: str) -> bool:
    return line.strip(" :-_|").lower() in SECTIONS


def _hide_references(text: str) -> str:
    """Other people's names and numbers, up to the next section."""
    lines, hiding = [], False
    for line in text.split("\n"):
        title = line.strip(" :-_|").lower()
        if title in REFERENCES:
            hiding = True
            lines.append(line)
            lines.append("[HIDDEN]")
        elif hiding and _is_heading(line):
            hiding = False
            lines.append(line)
        elif not hiding:
            lines.append(line)
    return "\n".join(lines)


def _hide_name(text: str, first_name: str, last_name: str) -> str:
    words = f"{first_name} {last_name}".split()
    if not words:
        return text

    # The whole name, also with the letters spaced out ("N O H A  S A A D")
    spaced = r"\s+".join(r"[ \t]?".join(re.escape(char) for char in word) for word in words)
    text = re.sub(rf"(?<!\w){spaced}(?!\w)", "[NAME]", text, flags=re.IGNORECASE)

    # With other names in between ("Noha Mohamed Saad"), or the other way round
    if len(words) > 1:
        first, last = re.escape(words[0]), re.escape(words[-1])
        between = r"(?:[ \t]+(?-i:[A-Z])[\w.'-]*){0,3}[ \t]+"
        text = re.sub(rf"(?<!\w)(?:{first}{between}{last}|{last},?[ \t]+{first})(?!\w)", "[NAME]", text, flags=re.IGNORECASE)

    # Each part alone, when it is written like a name: "Mark", not "mark"
    for word in {part for word in words for part in (word, *word.split("-"))}:
        if len(word) < 3:
            continue
        # "May 2020" is a date
        date = r"(?!\.?[ \t]+\d)" if word.lower() in MONTHS else ""
        forms = "|".join(re.escape(form) for form in {word.capitalize(), word.upper(), word[0].upper() + word[1:]})
        text = re.sub(rf"(?<!\w)(?:{forms})(?!\w){date}", "[NAME]", text)
    return text


def _hide_address(text: str) -> str:
    """A street address in the lines above the first section."""
    lines = text.split("\n")
    for i, line in enumerate(lines[:15]):
        if _is_heading(line):
            break
        parts = re.split(r"(\s*[|•·]\s*)", line)
        lines[i] = "".join(
            "[ADDRESS]" if STREET.search(part) and re.search(r"\d", part) and len(part) < 120 else part for part in parts
        )
    return "\n".join(lines)
