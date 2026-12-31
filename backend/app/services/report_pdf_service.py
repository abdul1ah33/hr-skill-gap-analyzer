"""
The gap analysis as a formal PDF, from the employee's last saved report. No AI
is called: the texts, the score and the courses are the saved ones. The soft
skills section shows the newest test results.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import TableBordersLayout
from fpdf.fonts import FontFace
from sqlalchemy.orm import Session

from app.crud.organization import get_organization
from app.models.employee import Employee
from app.models.gap_report import GapReport
from app.services.critical_skill_service import CriticalAlert, get_critical_alerts
from app.services.gap_analysis_service import SkillGapService
from app.services.soft_assessment_service import employee_section
from app.services.soft_course_service import SoftCourses, saved_soft_courses
from app.services.translation_service import Language, find_translations, localize
from app.soft_skills.schemas import SoftSkillSection

FONTS_DIR = Path(__file__).resolve().parent.parent / "data" / "fonts"
FONT = "IBM Plex Sans Arabic"

Color = tuple[int, int, int]
INK: Color = (31, 41, 55)
MUTED: Color = (107, 114, 128)
ACCENT: Color = (67, 56, 202)
WHITE: Color = (255, 255, 255)
LINE: Color = (209, 213, 219)
SHADE: Color = (243, 244, 246)
GREEN: Color = (21, 128, 61)
AMBER: Color = (180, 83, 9)
RED: Color = (185, 28, 28)
RED_SHADE: Color = (254, 242, 242)
AMBER_SHADE: Color = (255, 251, 235)

STATUS_COLORS = {
    "Ready": GREEN, "Nearly Ready": GREEN, "Needs Upskilling": AMBER, "Major Gaps": RED, "Not a Fit": RED,
    "meets_needs": GREEN, "some_gaps": AMBER, "large_gaps": RED,
}
SOFT_STATUS = {
    "meets_needs": "Meets what the job needs",
    "some_gaps": "Some gaps for this job",
    "large_gaps": "Large gaps for this job",
}

ALERTS = {
    "missing": "{skill}: missing (required: {required})",
    "below_level": "{skill}: {level}, below the required level ({required})",
    "not_confirmed": "{skill}: the last test did not confirm it",
    "other_name": "{skill}: only found under another name, {other}",
}

EN_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
AR_MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
)

# The same words as on the website (my_frontend/src/locales/ar.json)
ARABIC = {
    "Skill Gap Analysis Report": "تقرير تحليل فجوات المهارات",
    "Confidential": "سري",
    "Employee": "الموظف",
    "Employee number": "الرقم الوظيفي",
    "Position": "الوظيفة",
    "Department": "الإدارة",
    "Date of analysis": "تاريخ التحليل",
    "Report created": "تاريخ إصدار التقرير",
    "The employee's skills or the position changed after this analysis, so parts of it may be out of date.":
        "تغيّرت مهارات الموظف أو الوظيفة بعد هذا التحليل، لذلك قد تكون بعض أجزائه قديمة.",
    "Critical skills alert": "تنبيه بشأن المهارات الحرجة",
    "Critical skills to check": "مهارات حرجة تحتاج إلى مراجعة",
    "{skill}: missing (required: {required})": "{skill}: ناقصة (المستوى المطلوب: {required})",
    "{skill}: {level}, below the required level ({required})": "{skill}: {level}، أقل من المستوى المطلوب ({required})",
    "{skill}: the last test did not confirm it": "{skill}: لم يؤكدها الاختبار الأخير",
    "{skill}: only found under another name, {other}": "{skill}: وُجدت فقط باسم آخر، وهو {other}",
    "Don't assign work that needs these skills without supervision until this is resolved.":
        "لا تُسند عملًا يحتاج إلى هذه المهارات دون إشراف حتى تُعالج هذه النقطة.",
    "Check these skills before relying on them.": "راجع هذه المهارات قبل الاعتماد عليها.",
    "Checked on {date}, separately from the readiness score.": "تاريخ المراجعة: {date}، وهي منفصلة عن درجة الجاهزية.",
    "Readiness Score": "درجة الجاهزية",
    "out of 100": "من 100",
    "Ready": "جاهز",
    "Nearly Ready": "شبه جاهز",
    "Needs Upskilling": "يحتاج إلى تطوير المهارات",
    "Major Gaps": "فجوات كبيرة",
    "Not a Fit": "غير مناسب",
    "Limited to {score} because these essential skills are missing: {skills}. Without this limit it would be {without}.":
        "الدرجة محدودة عند {score} بسبب نقص المهارات الأساسية التالية: {skills}. وبدون هذا الحد كانت ستبلغ {without}.",
    "Matching skills: {matched} · To improve: {improve} · Missing: {missing}":
        "المهارات المطابقة: {matched} · تحتاج إلى تحسين: {improve} · الناقصة: {missing}",
    "Executive Summary": "الملخص التنفيذي",
    "Core Strengths": "نقاط القوة الأساسية",
    "Required Skills": "المهارات المطلوبة",
    "Skill": "المهارة",
    "Priority": "الأولوية",
    "Current level": "المستوى الحالي",
    "Required level": "المستوى المطلوب",
    "Result": "النتيجة",
    "Essential": "أساسية",
    "Optional": "اختيارية",
    "Beginner": "مبتدئ",
    "Intermediate": "متوسط",
    "Advanced": "متقدم",
    "None": "لا يوجد",
    "Matched": "مطابقة",
    "Needs Improvement": "تحتاج إلى تحسين",
    "Missing": "ناقصة",
    "shown as: {skill}": "ظهرت باسم: {skill}",
    "* Level confirmed by a skill test.": "* مستوى أكده اختبار المهارات.",
    "** The last test did not confirm this skill.": "** لم يؤكد الاختبار الأخير هذه المهارة.",
    "Development Plan": "خطة التطوير",
    "Expected time: {time}": "المدة المتوقعة: {time}",
    "Suggested resources: {resources}": "مصادر مقترحة: {resources}",
    "Recommended Courses": "الدورات الموصى بها",
    "For: {skills}": "للمهارات: {skills}",
    "{start} to {end}": "من {start} إلى {end}",
    "ended {date}, ask about the next run": "انتهت في {date}، اسأل عن موعد الدورة القادمة",
    "No matching course for: {skills}": "لا توجد دورة مناسبة لـ: {skills}",
    "None of the company's courses match these skill gaps.": "لا توجد لدى الجهة دورات تناسب هذه الفجوات.",
    "No course suggestions were saved with this analysis.": "لم تُحفظ اقتراحات دورات مع هذا التحليل.",
    "Soft Skills": "المهارات الشخصية",
    "Soft Skills Score": "درجة المهارات الشخصية",
    "This score is separate and is not part of the readiness score.": "هذه الدرجة منفصلة ولا تدخل في درجة الجاهزية.",
    "Meets what the job needs": "يلبّي ما تحتاجه الوظيفة",
    "Nearly meets what the job needs": "يلبّي ما تحتاجه الوظيفة تقريبًا",
    "Some gaps for this job": "بعض الفجوات بالنسبة لهذه الوظيفة",
    "Large gaps for this job": "فجوات كبيرة بالنسبة لهذه الوظيفة",
    "Based on {tested} of {total} soft skills.": "بناءً على {tested} من أصل {total} مهارات شخصية.",
    "Test level": "المستوى في الاختبار",
    "Job needs": "المستوى المطلوب",
    "Not shown": "لم تظهر",
    "How to improve: {skill}": "كيفية تحسين: {skill}",
    "Course: {title}": "دورة: {title}",
    "The soft skills test has not been taken yet.": "لم يُجرَ اختبار المهارات الشخصية بعد.",
    "About this report": "عن هذا التقرير",
    "The readiness score is calculated from the employee's skill levels and the levels the position requires. "
    "The texts and suggestions were written with the help of AI. Use this report together with the manager's own "
    "judgement, not as the only basis for a decision about the employee.":
        "تُحسب درجة الجاهزية من مستويات مهارات الموظف والمستويات التي تتطلبها الوظيفة. كُتبت النصوص والاقتراحات "
        "بمساعدة الذكاء الاصطناعي. يُستخدم هذا التقرير مع تقدير المدير، وليس أساسًا وحيدًا لاتخاذ قرار بشأن الموظف.",
    "HR representative": "ممثل الموارد البشرية",
    "Direct manager": "المدير المباشر",
    "Name": "الاسم",
    "Signature": "التوقيع",
    "Date": "التاريخ",
}


class NoSavedReportError(Exception):
    """There is no saved analysis in this language."""


class ReportOutdatedError(Exception):
    """The skills, the position or the organization changed since the analysis."""


class _Document(FPDF):
    """An A4 page with our fonts, in the reading direction of the language."""

    def __init__(self, language: Language, organization: str, title: str):
        super().__init__(format="A4")
        self.arabic = language == "ar"
        self.organization = organization
        self.report_title = title
        self.add_font(FONT, "", FONTS_DIR / "IBMPlexSansArabic-Regular.ttf")
        self.add_font(FONT, "B", FONTS_DIR / "IBMPlexSansArabic-Bold.ttf")
        self.set_text_shaping(True, direction="rtl" if self.arabic else None)
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=20)
        self.alias_nb_pages()
        self.set_title(title)
        self.set_lang(language)
        self.set_font(FONT, size=10)

    @property
    def start(self) -> str:
        """Where a line of text starts."""
        return "R" if self.arabic else "L"

    def t(self, text: str, **values) -> str:
        return (ARABIC[text] if self.arabic else text).format(**values)

    def day(self, value: date | datetime) -> str:
        if isinstance(value, datetime):
            value = value.astimezone().date()
        months = AR_MONTHS if self.arabic else EN_MONTHS
        return f"{value.day} {months[value.month - 1]} {value.year}"

    def listed(self, items: list[str]) -> str:
        return ("، " if self.arabic else ", ").join(items)

    def clean(self, text: str) -> str:
        """Without characters the font doesn't have, such as emoji."""
        known = self.current_font.cmap
        return "".join(c for c in " ".join(text.split()) if ord(c) in known)

    # ── Building blocks ──────────────────────────────────────────────────────
    def style(self, size: float = 10, bold: bool = False, color: Color = INK) -> None:
        self.set_font(FONT, "B" if bold else "", size)
        self.set_text_color(*color)

    def keep_together(self, height: float) -> None:
        if self.will_page_break(height):
            self.add_page()

    def text_block(self, text: str, size: float = 10, bold: bool = False, color: Color = INK, indent: float = 0) -> None:
        self.style(size, bold, color)
        self.set_x(self.l_margin + (0 if self.arabic else indent))
        self.multi_cell(
            self.epw - indent, size * 0.58, self.clean(text), align=self.start, new_x="LMARGIN", new_y="NEXT",
        )

    def heading(self, text: str) -> None:
        self.keep_together(42)  # never alone at the bottom of a page
        self.ln(5)
        self.style(13, True, ACCENT)
        self.cell(self.epw, 7, text, align=self.start, new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*LINE)
        self.line(self.l_margin, self.y, self.w - self.r_margin, self.y)
        self.ln(2.5)

    def item(self, marker: str, text: str) -> None:
        """A line of a list, with its number or bullet beside it."""
        width = 7
        self.style()
        height = self.multi_cell(self.epw - width, 5.8, self.clean(text), dry_run=True, output="HEIGHT")
        self.keep_together(min(height, 40))
        self.style(color=ACCENT, bold=True)
        top = self.y
        self.set_x(self.w - self.r_margin - width if self.arabic else self.l_margin)
        self.cell(width, 5.8, marker, align=self.start)
        self.set_y(top)
        self.text_block(text, indent=width)
        self.ln(0.8)

    def grid(self, header: list[str], rows: list[list[tuple[str, Color | None]]], widths: tuple[int, ...]) -> None:
        """A table; the first column is on the side where reading starts."""
        def ordered(cells):
            return list(reversed(cells)) if self.arabic else list(cells)

        self.style(9)
        self.set_draw_color(*LINE)
        with self.table(
            col_widths=tuple(ordered(widths)),
            text_align=self.start,
            borders_layout=TableBordersLayout.HORIZONTAL_LINES,
            headings_style=FontFace(emphasis="BOLD", color=INK, fill_color=SHADE),
            line_height=5.2,
            padding=1.3,
        ) as table:
            row = table.row()
            for text in ordered(header):
                row.cell(text)
            for cells in rows:
                row = table.row()
                for text, color in ordered(cells):
                    row.cell(self.clean(text), style=FontFace(
                        emphasis="BOLD" if color else "", color=color or INK, fill_color=WHITE,
                    ))

    def score(self, label: str, score: int, status: str, color: Color, notes: list[str]) -> None:
        """The score in a shaded box, with its label and the notes beside it."""
        self.style(9.5)
        width = self.epw - 46
        lines = [
            self.multi_cell(width, 5.4, self.clean(n), dry_run=True, output="HEIGHT", align=self.start) for n in notes
        ]
        height = max(26.0, 13 + sum(lines) + 3)
        self.keep_together(height + 3)
        top = self.y
        self.set_fill_color(*SHADE)
        self.rect(self.l_margin, top, self.epw, height, style="F", round_corners=True, corner_radius=2)

        side = self.w - self.r_margin - 40 if self.arabic else self.l_margin
        self.set_xy(side, top + 4)
        self.style(26, True, color)
        self.cell(40, 12, str(score), align="C")
        self.set_xy(side, top + 16)
        self.style(9, color=MUTED)
        self.cell(40, 5, self.t("out of 100"), align="C")

        left = self.l_margin + (4 if self.arabic else 42)
        self.set_xy(left, top + 4)
        self.style(12, True, color)
        self.cell(width, 7, f"{label}: {status}", align=self.start)
        self.set_xy(left, top + 12)
        self.style(9.5)
        for note in notes:
            self.set_x(left)
            self.multi_cell(width, 5.4, self.clean(note), align=self.start, new_x="LMARGIN", new_y="NEXT")
        self.set_y(top + height + 3)

    def alert(self, title: str, lines: list[str], color: Color, shade: Color) -> None:
        """A colored box with a bold title."""
        width = self.epw - 10
        lines = [self.clean(line) for line in lines]
        self.style(9.5)
        height = 14 + sum(
            self.multi_cell(width, 5.4, line, dry_run=True, output="HEIGHT", align=self.start) for line in lines
        )
        self.keep_together(height + 3)
        top = self.y
        self.set_fill_color(*shade)
        self.rect(self.l_margin, top, self.epw, height, style="F")
        self.set_fill_color(*color)
        self.rect(self.w - self.r_margin - 1.2 if self.arabic else self.l_margin, top, 1.2, height, style="F")
        self.set_xy(self.l_margin + 5, top + 3)
        self.style(11, True, color)
        self.cell(width, 6, title, align=self.start)
        self.set_y(top + 10)
        self.style(9.5)
        for line in lines:
            self.set_x(self.l_margin + 5)
            self.multi_cell(width, 5.4, line, align=self.start, new_x="LMARGIN", new_y="NEXT")
        self.set_y(top + height + 3)

    # ── Every page ───────────────────────────────────────────────────────────
    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.style(8, color=MUTED)
        self.cell(self.epw, 5, self.clean(f"{self.organization} · {self.report_title}"), align=self.start)
        self.ln(9)

    def footer(self) -> None:
        self.set_y(-14)
        self.style(8, color=MUTED)
        top = self.y
        self.cell(self.epw, 5, self.t("Confidential"), align=self.start)
        self.set_y(top)
        # The number of pages is filled in at the end, and shaping would break its placeholder
        self.set_text_shaping(False)
        self.cell(self.epw, 5, f"{self.page_no()} / {{nb}}", align="L" if self.arabic else "R")
        self.set_text_shaping(True, direction="rtl" if self.arabic else None)


# ==========================================
# Which report
# ==========================================
def create_report_pdf(
    db: Session, employee: Employee, language: Language = "en", allow_outdated: bool = False,
) -> bytes:
    """
    Raises:
        NoSavedReportError: no analysis was saved in this language.
        ReportOutdatedError: it is out of date and allow_outdated is not set.
    """
    service = SkillGapService()
    report = service.latest_report(db, employee.id, language)
    if report is None:
        raise NoSavedReportError
    outdated = not service.is_current(db, employee, report)
    if outdated and not allow_outdated:
        raise ReportOutdatedError

    organization = get_organization(db)
    soft = localize(db, employee_section(db, employee), language) if employee.position else None
    alerts = [alert for found in get_critical_alerts(db, employee.id) for alert in found.alerts]
    names = _names(db, employee, report, organization.name if organization else "", alerts) if language == "ar" else {}
    soft_courses = saved_soft_courses(db, language)
    return bytes(_write(employee, report, soft, soft_courses, alerts, organization.name if organization else "", names, language, outdated))


def _names(
    db: Session, employee: Employee, report: GapReport, organization: str, alerts: list[CriticalAlert],
) -> dict[str, str]:
    texts = {report.job_title, organization}
    if employee.position and employee.position.department:
        texts.add(employee.position.department.name)
    texts |= {entry["skill"] for entries in report.skill_diff.values() for entry in entries}
    texts |= {r["employee_skill"] for r in report.gap_analysis.get("reconciled_skills", [])}
    texts |= {p["skill"] for p in report.gap_analysis.get("upskill_pathways", [])}
    texts |= {name for alert in alerts for name in (alert.skill, alert.employee_skill) if name}
    return {english.lower(): arabic for english, arabic in find_translations(db, texts).items()}


# ==========================================
# The document
# ==========================================
def _write(
    employee: Employee,
    report: GapReport,
    soft: SoftSkillSection | None,
    soft_courses: SoftCourses | None,
    alerts: list[CriticalAlert],
    organization: str,
    names: dict[str, str],
    language: Language,
    outdated: bool,
) -> bytearray:
    def tn(name: str) -> str:
        return names.get(name.lower(), name)

    pdf = _Document(language, tn(organization), "")
    t = pdf.t
    pdf.report_title = t("Skill Gap Analysis Report")
    pdf.set_title(f"{pdf.report_title} - {employee.first_name} {employee.last_name}")
    pdf.add_page()
    gap, diff = report.gap_analysis, report.skill_diff

    # ── Title and employee ───────────────────────────────────────────────────
    if organization:
        pdf.text_block(tn(organization), 11, color=MUTED)
    pdf.text_block(pdf.report_title, 20, bold=True, color=ACCENT)
    pdf.ln(3)
    department = employee.position.department if employee.position else None
    facts = [
        ("Employee", f"{employee.first_name} {employee.last_name}"),
        ("Employee number", employee.employee_number or "-"),
        ("Position", tn(report.job_title)),
        ("Department", tn(department.name) if department else "-"),
        ("Date of analysis", pdf.day(report.created_at)),
        ("Report created", pdf.day(date.today())),
    ]
    half = pdf.epw / 2
    for i in range(0, len(facts), 2):
        pdf.keep_together(13)
        top = pdf.y
        bottom = top
        for column, (label, value) in enumerate(facts[i:i + 2]):
            x = pdf.l_margin + half * ((1 - column) if pdf.arabic else column)
            pdf.set_xy(x, top)
            pdf.style(8.5, color=MUTED)
            pdf.cell(half, 4.5, t(label), align=pdf.start)
            pdf.set_xy(x, top + 4.5)
            pdf.style(10.5, True)
            pdf.multi_cell(half - 2 if not pdf.arabic else half, 5.8, pdf.clean(value), align=pdf.start)
            bottom = max(bottom, pdf.y + 5.8 if pdf.y == top + 4.5 else pdf.y)
        pdf.set_y(bottom + 2)
    if outdated:
        pdf.text_block(
            t("The employee's skills or the position changed after this analysis, so parts of it may be out of date."),
            9.5, bold=True, color=RED,
        )
    pdf.ln(2)

    _critical_alerts(pdf, alerts, tn)

    # ── Score and summary ────────────────────────────────────────────────────
    notes = [t(
        "Matching skills: {matched} · To improve: {improve} · Missing: {missing}",
        matched=len(diff["matched"]), improve=len(diff["needs_improvement"]), missing=len(diff["unmatched"]),
    )]
    limit = gap.get("score_limit")
    if limit:
        notes.append(t(
            "Limited to {score} because these essential skills are missing: {skills}. "
            "Without this limit it would be {without}.",
            score=report.readiness_score,
            skills=pdf.listed([tn(s) for s in limit["missing_skills"]]),
            without=limit["score_without_limit"],
        ))
    pdf.score(
        t("Readiness Score"), report.readiness_score, t(report.readiness_status),
        STATUS_COLORS[report.readiness_status], notes,
    )

    pdf.heading(t("Executive Summary"))
    pdf.text_block(gap["managerial_summary"])

    if gap.get("core_strengths"):
        pdf.heading(t("Core Strengths"))
        for strength in gap["core_strengths"]:
            pdf.item("•", strength)

    _required_skills(pdf, diff, gap, tn)
    _development_plan(pdf, gap, tn)
    _courses(pdf, report.courses, bool(diff["needs_improvement"] or diff["unmatched"]), tn)
    if soft is not None:
        _soft_skills(pdf, soft, soft_courses)
    _closing(pdf)
    return pdf.output()


def _critical_alerts(pdf: _Document, alerts: list[CriticalAlert], tn) -> None:
    t = pdf.t
    checked = t("Checked on {date}, separately from the readiness score.", date=pdf.day(date.today()))
    for severity, title, advice, color, shade in (
        ("red", "Critical skills alert",
         "Don't assign work that needs these skills without supervision until this is resolved.", RED, RED_SHADE),
        ("amber", "Critical skills to check", "Check these skills before relying on them.", AMBER, AMBER_SHADE),
    ):
        lines = [
            "• " + t(
                ALERTS[alert.reason],
                skill=tn(alert.skill),
                level=t(alert.employee_level or "None"),
                required=t(alert.required_level),
                other=tn(alert.employee_skill or ""),
            )
            for alert in alerts if alert.severity == severity
        ]
        if lines:
            pdf.alert(t(title), [*lines, t(advice), checked], color, shade)


def _required_skills(pdf: _Document, diff: dict, gap: dict, tn) -> None:
    t = pdf.t
    other_names = {r["target_skill"].strip().lower(): r["employee_skill"] for r in gap.get("reconciled_skills", [])}
    marks = set()
    rows = []
    for category, result, color in (
        ("matched", "Matched", GREEN), ("needs_improvement", "Needs Improvement", AMBER), ("unmatched", "Missing", RED),
    ):
        for entry in sorted(diff[category], key=lambda e: (e["priority"] != "Essential", tn(e["skill"]))):
            name = tn(entry["skill"])
            other = other_names.get(entry["skill"].strip().lower())
            if other:
                name += f" ({t('shown as: {skill}', skill=tn(other))})"
            mark = "**" if entry.get("not_confirmed") else "*" if entry.get("verified") else ""
            marks.add(mark)
            level = entry["employee_level"]
            rows.append([
                (name, None), (t(entry["priority"]), None),
                (t(level if level else "None") + (f" {mark}" if mark else ""), None),
                (t(entry["required_level"]), None), (t(result), color),
            ])
    pdf.heading(t("Required Skills"))
    pdf.grid([t(h) for h in ("Skill", "Priority", "Current level", "Required level", "Result")], rows, (34, 13, 16, 16, 21))
    pdf.ln(1.5)
    if "*" in marks:
        pdf.text_block(t("* Level confirmed by a skill test."), 8.5, color=MUTED)
    if "**" in marks:
        pdf.text_block(t("** The last test did not confirm this skill."), 8.5, color=MUTED)


def _development_plan(pdf: _Document, gap: dict, tn) -> None:
    t = pdf.t
    if not gap.get("upskill_pathways"):
        return
    pdf.heading(t("Development Plan"))
    for number, pathway in enumerate(gap["upskill_pathways"], start=1):
        pdf.keep_together(24)
        pdf.text_block(f"{number}. {tn(pathway['skill'])} ({t(pathway['priority'])})", 11, bold=True)
        pdf.ln(1)
        for step in pathway["tactical_steps"]:
            pdf.item("•", step)
        if pathway.get("estimated_timeline"):
            pdf.text_block(t("Expected time: {time}", time=pathway["estimated_timeline"]), 9, color=MUTED, indent=7)
        if pathway.get("suggested_resources"):
            pdf.text_block(
                t("Suggested resources: {resources}", resources=pdf.listed(pathway["suggested_resources"])),
                9, color=MUTED, indent=7,
            )
        pdf.ln(3)


def _course_dates(pdf: _Document, start: date | None, end: date | None) -> str | None:
    if end and end < date.today():
        return pdf.t("ended {date}, ask about the next run", date=pdf.day(end))
    if start and end:
        return pdf.t("{start} to {end}", start=pdf.day(start), end=pdf.day(end))
    return pdf.day(start) if start else None


def _courses(pdf: _Document, courses: dict | None, has_gaps: bool, tn) -> None:
    t = pdf.t
    if courses is None:
        if has_gaps:
            pdf.heading(t("Recommended Courses"))
            pdf.text_block(t("No course suggestions were saved with this analysis."), color=MUTED)
        return
    if not (courses["recommended_courses"] or courses["unaddressed_gaps"]):
        return
    pdf.heading(t("Recommended Courses"))
    if not courses["recommended_courses"]:
        pdf.text_block(t("None of the company's courses match these skill gaps."))
    for course in courses["recommended_courses"]:
        pdf.keep_together(18)
        pdf.item("•", course["title"])
        details = [t("For: {skills}", skills=pdf.listed([tn(s) for s in course["addressed_gaps"]]))]
        start, end = (date.fromisoformat(d) if d else None for d in (course["start_date"], course["end_date"]))
        when = _course_dates(pdf, start, end)
        if when:
            details.append(when)
        pdf.text_block(" · ".join(details), 9, color=MUTED, indent=7)
        pdf.ln(1.5)
    if courses["unaddressed_gaps"]:
        skills = pdf.listed([tn(gap["skill"]) for gap in courses["unaddressed_gaps"]])
        pdf.text_block(t("No matching course for: {skills}", skills=skills), 9, color=MUTED)


def _soft_skills(pdf: _Document, soft: SoftSkillSection, courses: SoftCourses | None) -> None:
    t = pdf.t
    pdf.heading(t("Soft Skills"))
    tested = [skill for skill in soft.skills if skill.status != "not_tested"]
    if not tested:
        pdf.text_block(t("The soft skills test has not been taken yet."), color=MUTED)
        return

    to_improve = [skill for skill in tested if skill.status == "needs_improvement"]
    if soft.score is not None and soft.status:
        nearly = soft.status == "meets_needs" and to_improve
        notes = [t("This score is separate and is not part of the readiness score.")]
        if soft.tested < soft.total:
            notes.append(t("Based on {tested} of {total} soft skills.", tested=soft.tested, total=soft.total))
        pdf.score(
            t("Soft Skills Score"), soft.score,
            t("Nearly meets what the job needs" if nearly else SOFT_STATUS[soft.status]),
            STATUS_COLORS[soft.status], notes,
        )

    results = {"matched": ("Matched", GREEN), "needs_improvement": ("Needs Improvement", AMBER)}
    rows = []
    for skill in tested:
        result, color = results.get(skill.status, (None, None))
        rows.append([
            (skill.name, None), (t(skill.assessed_level or "Not shown"), None),
            (t(skill.required_level) if skill.required_level else "-", None), (t(result) if result else "-", color),
        ])
    pdf.grid([t(h) for h in ("Skill", "Test level", "Job needs", "Result")], rows, (40, 20, 20, 20))
    for skill in to_improve:
        if not skill.habits:
            continue
        pdf.ln(3)
        pdf.keep_together(20)
        pdf.text_block(t("How to improve: {skill}", skill=skill.name), 10.5, bold=True)
        pdf.ln(1)
        for habit in skill.habits:
            pdf.item("•", habit)
        for course in (courses or {}).get(skill.construct_id, []):
            pdf.keep_together(14)
            pdf.item("•", t("Course: {title}", title=course.title))
            when = _course_dates(pdf, course.start_date, course.end_date)
            if when:
                pdf.text_block(when, 9, color=MUTED, indent=7)
    pdf.ln(1.5)
    pdf.text_block(soft.note, 8.5, color=MUTED)


def _closing(pdf: _Document) -> None:
    t = pdf.t
    pdf.keep_together(85)
    pdf.heading(t("About this report"))
    pdf.text_block(t(
        "The readiness score is calculated from the employee's skill levels and the levels the position requires. "
        "The texts and suggestions were written with the help of AI. Use this report together with the manager's own "
        "judgement, not as the only basis for a decision about the employee."
    ), 9, color=MUTED)
    pdf.ln(8)
    width, top = (pdf.epw - 14) / 2, pdf.y
    for column, person in enumerate(("HR representative", "Direct manager")):
        x = pdf.l_margin + (width + 14) * ((1 - column) if pdf.arabic else column)
        pdf.set_xy(x, top)
        pdf.style(10.5, True)
        pdf.cell(width, 6, t(person), align=pdf.start)
        pdf.style(9, color=MUTED)
        for row, field in enumerate(("Name", "Signature", "Date"), start=1):
            y = top + row * 11
            pdf.set_xy(x, y)
            pdf.cell(width, 5, t(field), align=pdf.start)
            start, end = (x, x + width - 20) if pdf.arabic else (x + 20, x + width)
            pdf.line(start, y + 5, end, y + 5)
    pdf.set_y(top + 40)
