# 009 – GitLab CI pipeline on every push

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Sonnet 5.5)
- **Story / spec:** Story 0 (pipeline criterion) – no spec (build infrastructure)
- **Commit / MR:** see git history
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Another part: implement a GitLab runner which runs the tests for the project on each push. [screenshot of the runner list: #79 shell (online, idle), #78 shell (paused), #1 Docker-Runner tag `build` (online, active)]

## Context given
Screenshot of the instance runners, `justfile`, `requirements.md` (CI: stages lint + test, JUnit report, one check command, never weaken checks).

## Result
- `.gitlab-ci.yml`: stages `lint` (`just lint types arch`) and `test` (`just test-ci`), `default` with image `python:3.13-slim`, tag `build`, `uv` and `just` installed via pip (`rust-just`), `UV_FROZEN=1`, cache keyed on `uv.lock`, JUnit report as artifact and test report, `workflow:rules` so a push with an open MR does not create two pipelines.
- `justfile`: `test-ci` (fast tests plus `report.xml`); `.gitignore`: `report.xml`, `.cache/`.
- Verification: the exact CI commands run green in a clean copy of the last commit with freshly pip-installed `uv`/`rust-just` (102 tests, 4 layer/lint checks). YAML parses. The server-side CI linter could not be used (403, token without API scope). **No pipeline has run on the server yet.**
- Docs: README (CI section), architecture (CI row, decision log, commands), backlog (Story 0 pipeline criterion, not ticked), diary.

## Decision
Docker runner (tag `build`, active, many jobs) instead of the shell runners: no dependency on what is installed on a host (`#79` unknown, `#78` paused). Adopted. Risks, not verifiable from here: Docker Hub reachable from the runner (image pull), the runner accepts untagged-vs-tagged as configured, pip can reach PyPI.

## Agent mistakes or rejected proposals
None. Claimed nothing about a green pipeline; the Story 0 checkbox stays open until the first run on the server. Rejected: using `just check` as a single job (no visible stages, no JUnit) and the uv image from ghcr.io (access unknown).

## Reflection
A CI file cannot be fully proven locally: the clean-room replay shows the commands work, not that the runner can pull images or reach PyPI. The first push is the real test. Also, CI is only useful if the team does not weaken checks to get green (course rule).

## Files changed
`.gitlab-ci.yml`, `justfile`, `.gitignore`, `README.md`, `docs/architektur.md`, `docs/backlog.md`, `docs/tagebuch.md`, `project-course/README.md`, this entry.
