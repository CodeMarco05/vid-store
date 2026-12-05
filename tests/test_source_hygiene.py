"""Spec 11 S5: source files hold no invisible or direction-changing characters.

Such characters can make code or a file name look different from what it is ("Trojan Source").
They are written as escapes (backslash-u plus four digits) in strings instead.
"""

import unicodedata
from pathlib import Path

ROOT = Path(__file__).parents[1]
FOLDERS = ["src", "tests", "scripts"]
SUFFIXES = {".py", ".js", ".css", ".html", ".toml", ".yml", ".yaml"}
ROOT_FILES = ["justfile", "Dockerfile", "compose.yaml", ".gitlab-ci.yml", "pyproject.toml"]
BIDI_CONTROLS = {chr(code) for code in (*range(0x202A, 0x202F), *range(0x2066, 0x206A))}
HIDDEN_CATEGORIES = {"Cc", "Cf", "Zl", "Zp", "Zs", "Cn"}


def is_hidden(char: str) -> bool:
    """Not a visible character; the plain space, newline, carriage return and tab are fine."""
    if char in " \n\r\t":
        return False
    return unicodedata.category(char) in HIDDEN_CATEGORIES or char in BIDI_CONTROLS


def source_files() -> list[Path]:
    found = [ROOT / name for name in ROOT_FILES if (ROOT / name).is_file()]
    for folder in FOLDERS:
        for path in (ROOT / folder).rglob("*"):
            skipped = {".venv", "__pycache__", "fonts"} & set(path.parts)
            if path.is_file() and path.suffix in SUFFIXES and not skipped:
                found.append(path)
    return found


def test_the_check_recognises_hidden_characters() -> None:
    for code in (0x1B, 0x7F, 0x85, 0xA0, 0x200B, 0x200D, 0x2028, 0x2029, 0x202E, 0x2066, 0xFEFF):
        assert is_hidden(chr(code)), hex(code)
    for char in ("a", " ", "\n", "\t", "ö", "~", chr(0x1F600), chr(0x65E5)):
        assert not is_hidden(char), repr(char)


def test_the_project_has_source_files_to_check() -> None:
    names = {path.name for path in source_files()}
    assert {"stream.py", "records.py", "app.js", "justfile"} <= names


def test_no_source_file_contains_hidden_characters() -> None:
    offenders = []
    for path in source_files():
        for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), start=1):
            found = sorted({f"U+{ord(char):04X}" for char in line if is_hidden(char)})
            if found:
                offenders.append(f"{path.relative_to(ROOT)}:{number}: {', '.join(found)}")
    assert not offenders, "hidden characters in source files:\n" + "\n".join(offenders)
