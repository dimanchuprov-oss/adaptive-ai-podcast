from datetime import date

import pytest
from pydantic import ValidationError

from app.api.routes.courses import CreateCourseRequest


def test_course_creation_accepts_optional_scheduled_date():
    course = CreateCourseRequest(title="Курс", scheduled_date="2026-12-18")

    assert course.scheduled_date == date(2026, 12, 18)


def test_course_creation_defaults_to_no_scheduled_date():
    course = CreateCourseRequest(title="Бессрочный курс")

    assert course.scheduled_date is None


def test_course_creation_rejects_invalid_scheduled_date():
    with pytest.raises(ValidationError):
        CreateCourseRequest(title="Курс", scheduled_date="не дата")


@pytest.mark.parametrize("category", ["Маркетинг", "Аналитика", "Дизайн", "Разработка"])
def test_course_creation_accepts_catalog_categories(category):
    course = CreateCourseRequest(title="Курс", category=category)

    assert course.category == category


def test_course_creation_rejects_unknown_category():
    with pytest.raises(ValidationError):
        CreateCourseRequest(title="Курс", category="Музыка")
