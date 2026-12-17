"""Shared pytest setup."""

import pytest
import typer.rich_utils


@pytest.fixture(autouse=True)
def _plain_help_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Typer forces coloured help output on GitHub Actions (GITHUB_ACTIONS is set).

    The tests compare plain text, so switch that off everywhere.
    """
    monkeypatch.setattr(typer.rich_utils, "FORCE_TERMINAL", False)
