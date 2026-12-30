"""Personal details must be gone from the text before it goes to the AI, and the skills must stay."""
import pytest

from app.services.resume_privacy import find_contact_details, hide_personal_details, is_arabic_resume

CLASSIC = """Noha Mohamed Saad
Electrical Technician
12 El Tahrir Street, Dokki, Cairo | +20 100 123 4567 | noha.saad@example.com
https://www.linkedin.com/in/noha-saad-123 | github.com/nsaad
Date of Birth: 14/03/1994 | Nationality: Egyptian
Marital Status: Single
National ID: 29403141234567

SUMMARY
Noha is a technician with 6 years of experience in ASP.NET, Node.js and Socket.io.

EXPERIENCE
Senior Technician - Delta Port Services (01.2019 - 03.2021)
2018 - 2022 maintained 380 volt panels and 1,500,000 EGP of equipment
Mobile: Flutter, React Native
Address customer complaints within 24 hours

EDUCATION
B.Sc. Electrical Engineering, Cairo University, 2016

REFERENCES
Dr. Hany Morsi, 0122 333 4444, hany@example.com
Mona Ragab, Delta Port Services
LANGUAGES
English (fluent)"""


def _hidden(text, first="Noha", last="Saad", **kwargs):
    return hide_personal_details(text, first, last, **kwargs)


def test_personal_details_are_hidden_and_the_rest_stays():
    hidden = _hidden(CLASSIC)

    for secret in (
        "Noha", "Saad", "Mohamed", "noha", "saad", "Tahrir", "Dokki", "4567", "@", "linkedin.com/", "github.com", "14/03",
        "1994", "Egyptian", "Single", "2940314", "Hany", "Morsi", "Mona", "4444",
    ):
        assert secret not in hidden, secret
    for kept in (
        "Electrical Technician", "6 years of experience in ASP.NET, Node.js and Socket.io", "01.2019 - 03.2021",
        "2018 - 2022 maintained 380 volt panels and 1,500,000 EGP", "Mobile: Flutter, React Native", "Delta Port Services",
        "Address customer complaints within 24 hours", "Cairo University, 2016", "English (fluent)",
    ):
        assert kept in hidden, kept


@pytest.mark.parametrize("phone", [
    "01001234567", "+20 100 123 4567", "0100-123-4567", "(010) 0123 4567", "0020 100 1234567", "+1 (555) 123-4567",
    "010 2019 4567", "+44 20 7946 0958", "02 2735 1234",
])
def test_phone_numbers(phone):
    text = f"Sam Lee\n{phone}\nSKILLS\nExcel"
    assert find_contact_details(text).phone == phone
    assert "[PHONE]" in _hidden(text) and phone[-4:] not in _hidden(text)


@pytest.mark.parametrize("period", ["2018 - 2022", "2015-2019", "01.2019 - 03.2021", "06/2018 - 12/2019", "2019 2020 2021"])
def test_dates_are_not_phone_numbers(period):
    text = f"Technician {period}"
    assert _hidden(text) == text
    assert find_contact_details(text).phone == ""


@pytest.mark.parametrize("text, first, last", [
    ("NOHA SAAD\nTechnician", "Noha", "Saad"),
    ("Curriculum Vitae\nNoha Mohamed Saad\nCairo, Egypt", "Noha", "Mohamed Saad"),
    ("Name: Noha Saad\nAge: 30", "Noha", "Saad"),
    ("Personal Information\nFull Name: Noha Saad", "Noha", "Saad"),
    ("Software Engineer | Noha Saad | Cairo", "Noha", "Saad"),
    ("Noha\nSaad\nTechnician", "Noha", "Saad"),
    ("Delta Horizon\nNoha Saad\nnoha.saad@example.com", "Noha", "Saad"),
    ("Jean-Luc O'Neil\nDesigner", "Jean-Luc", "O'Neil"),
    ("Capt. Noha Saad\nLecturer", "Noha", "Saad"),
    ("Dr. Eng. Noha Saad", "Noha", "Saad"),
    ("NERMEEN\nASHRAF ZAKI\nTeacher\nnermeen.zaki@example.com", "Nermeen", "Ashraf Zaki"),
    ("NERMEEN\nASHRAF ZAKI\nTeacher", "Nermeen", "Ashraf Zaki"),
    ("0100 123 4567\nsalma.radwan@example.com\nCONTACT\nCairo\nSKILLS\nPython, Django\nReact\nDocker\nGit\n"
     "Blue Wave\nSALMA HESHAM RADWAN\nDeveloper", "Salma", "Hesham Radwan"),
    ("SENIOR ELECTRICAL ENGINEER\nPort Said\nSUMMARY", "", ""),
])
def test_the_suggested_name(text, first, last):
    found = find_contact_details(text)
    assert (found.first_name, found.last_name) == (first, last)


@pytest.mark.parametrize("written", [
    "NOHA SAAD", "noha saad", "Noha M. Saad", "Saad, Noha", "Noha  Mohamed Ali Saad", "N O H A S A A D", "Noha\nSaad",
])
def test_the_name_in_other_forms(written):
    assert _hidden(f"{written}\nworked here").lower().count("saad") == 0
    assert "worked here" in _hidden(f"{written}\nworked here")


def test_a_name_that_is_also_a_word():
    text = "May Mark\nMay 2020 - Jun 2021: mark exams, may travel. May was promoted, says MARK."
    hidden = _hidden(text, "May", "Mark")
    assert hidden == "[NAME]\nMay 2020 - Jun 2021: mark exams, may travel. [NAME] was promoted, says [NAME]."


def test_words_hr_adds_are_hidden():
    hidden = _hidden("Lives near Blue Mosque.\nWorked at Acme\nCorp with excel", also_hide=["blue mosque", " Acme Corp ", ""])
    assert hidden == "Lives near [HIDDEN].\nWorked at [HIDDEN] with excel"


def test_details_in_a_table_or_on_the_next_line():
    hidden = _hidden("Date of Birth | 1 May 1990\nGender\nFemale\nGitHub\nExcel\nReligion:\nMuslim")
    assert "1990" not in hidden and "Female" not in hidden and "Muslim" not in hidden
    assert "GitHub\nExcel" in hidden


def test_an_arabic_resume_and_a_little_arabic():
    assert is_arabic_resume("نهى سعد\nفني كهرباء بخبرة ست سنوات في الصيانة\nExcel")
    text = "Noha Saad نهى سعد\nTechnician with six years of experience in maintenance of panels"
    assert not is_arabic_resume(text) and not is_arabic_resume("") and not is_arabic_resume("123")
    assert _hidden(text).startswith("[NAME] [ARABIC TEXT]\nTechnician")
