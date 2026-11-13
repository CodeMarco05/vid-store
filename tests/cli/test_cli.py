from typer.testing import CliRunner

from vidstore.cli.app import app

runner = CliRunner()


def test_hello_prints_greeting() -> None:
    result = runner.invoke(app, ["hello", "Ada"])
    assert result.exit_code == 0
    assert result.stdout.strip() == "Hello, Ada!"


def test_hello_without_name_greets_world() -> None:
    result = runner.invoke(app, ["hello"])
    assert result.exit_code == 0
    assert result.stdout.strip() == "Hello, world!"
