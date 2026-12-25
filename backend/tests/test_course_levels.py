import pytest

from app.utils.course_levels import course_for_level, course_series

pytestmark = pytest.mark.unit


def test_series_are_found_from_titles():
    series = course_series({
        1: "برنامج MS-Excel (مستوى ثاني)", 2: "برنامج MS-Excel (مستوى أول)",
        3: "تحليل البيانات بالموانئ– متقدم", 4: "تحليل البيانات بالموانئ",
        5: "Safety Level 2", 6: "Safety Level 1",
        7: "اللغة الإنجليزية (المستوى الثاني)", 8: "اللغة الإنجليزية (المستوى الأول)",
        9: "اللغة الإنجليزية (Conversation)",
        10: "إدارة المشروعات- (إدارة المخاطر)", 11: "إدارة المشروعات (إدارة الجدول الزمني)",
        12: "دورة متقدمة لإعداد المدربين", 13: "First Aid", 14: "First Aid",
    })

    assert series == {
        1: [2, 1], 2: [2, 1], 3: [4, 3], 4: [4, 3], 5: [6, 5], 6: [6, 5], 7: [8, 7], 8: [8, 7], 9: [8, 7],
    }


@pytest.mark.parametrize("size, expected", [
    (2, [1, 2, 2]), (3, [1, 2, 3]), (6, [1, 3, 5]),
])
def test_starting_course_per_level(size, expected):
    series = list(range(1, size + 1))

    assert [course_for_level(series, level) for level in ("None", "Beginner", "Intermediate")] == expected
