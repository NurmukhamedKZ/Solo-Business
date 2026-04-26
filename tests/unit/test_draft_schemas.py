import pytest
from pydantic import ValidationError

from apps.shared.schemas.drafts import XContent


def test_x_content_rejects_over_280_chars():
    with pytest.raises(ValidationError):
        XContent(body="a" * 281)


def test_x_content_accepts_280():
    c = XContent(body="a" * 280)
    assert len(c.body) == 280


def test_x_content_strips_whitespace():
    c = XContent(body="   hello   ")
    assert c.body == "hello"


def test_x_content_rejects_blank_after_strip():
    with pytest.raises(ValidationError):
        XContent(body="   ")
