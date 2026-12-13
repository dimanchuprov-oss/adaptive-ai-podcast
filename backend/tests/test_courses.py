import pytest
from pydantic import ValidationError

from app.api.routes.courses import CreateCourseRequest


@pytest.mark.parametrize("category", ["Маркетинг", "Аналитика", "Дизайн", "Разработка"])
def test_course_creation_accepts_catalog_categories(category):
    course = CreateCourseRequest(title="Курс", category=category)

    assert course.category == category


def test_course_creation_rejects_unknown_category():
    with pytest.raises(ValidationError):
        CreateCourseRequest(title="Курс", category="Музыка")
