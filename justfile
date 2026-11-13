# vidstore – run `just` to list all commands

default:
    @just --list

# Install the environment from uv.lock
setup:
    uv sync

# Run the CLI, e.g. `just run hello Ada`
run *ARGS:
    uv run vidstore {{ARGS}}

# Fast tests (skips tests marked slow)
test:
    uv run pytest -m "not slow"

# Fast tests with a JUnit report (used by CI)
test-ci:
    uv run pytest -m "not slow" --junitxml=report.xml

# All tests including slow ones
test-all:
    uv run pytest

# Lint and format check
lint:
    uv run ruff check .
    uv run ruff format --check .

# Auto-fix lint issues and format the code
fmt:
    uv run ruff check --fix .
    uv run ruff format .

# Static type check
types:
    uv run mypy src tests

# Architecture rules (layer dependencies)
arch:
    uv run lint-imports

# The one check command: lint + types + architecture + fast tests (same in CI)
check: lint types arch test
