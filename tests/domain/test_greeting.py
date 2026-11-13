import pytest

from vidstore.domain.greeting import greeting


def test_greets_the_given_name() -> None:
    assert greeting("Ada") == "Hello, Ada!"


def test_defaults_to_world() -> None:
    assert greeting() == "Hello, world!"


@pytest.mark.parametrize("blank", ["", " ", "\t\n"])
def test_blank_name_falls_back_to_world(blank: str) -> None:
    assert greeting(blank) == "Hello, world!"


def test_surrounding_whitespace_is_trimmed() -> None:
    assert greeting("  Ada  ") == "Hello, Ada!"
