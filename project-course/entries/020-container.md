# 020 – Container image, compose, manual CI build to the registry, README quickstarts

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 9 (extended), Story 0 (pipeline); `docs/specs/10-container.md` (draft, implemented)
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Okay next step. Now we need a docker file, docker compose and a building step in the pipeline. Add those and veryfy with the local docker instance on my pc. Then in the step build it and upload it to the artifactory. this should happen on manual trigger in the ui of gitlab. then use the commit hash as a tag

Agent question (answered): which registry is meant by "artifactory" → **GitLab Container Registry**; which hash form → **short hash**.

During the step:
> In diesem Zug bitte update auch das Readme mit Instructions. Erstens für die lokale Ausführung, was alles benötigt wird für das uv Projekt etc. Dann auch einmal für den Docker Build, um es zum Laufen zu bekommen mit dem Docker Command für das Bauen und Starten. Teste das dann einmal lokal.
>
> Du kannst die Pipeline mit dem Linten und Testen auch abhaken. Sie läuft grün.

## Context given
Project files, `.gitlab-ci.yml`, local Docker Desktop (29.7, arm64).

## Result
- `Dockerfile` (two stages, `uv` pinned via pip, `uv sync --frozen --no-dev --no-editable`, runtime only the venv, user uid 10001, health check, default `vidstore serve --host 0.0.0.0`), `.dockerignore` (excludes `authors.local.md`, `.env`, `.git`, tests, docs), `compose.yaml` (port on `127.0.0.1` only, `init`, `no-new-privileges`, no capabilities).
- Local checks: build, user, image contents, web UI round trip, health, stop, CLI with a mounted folder, compose up/down, not reachable via the LAN address.
- CI: new stage `build`, manual job `build-image` (after lint and test, `allow_failure`), Kaniko pushes `$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA` with the job's own registry credentials. The exact job script was run locally in the Kaniko image against a password-protected test registry (disabled registry / wrong password / success).
- justfile group "5 container" (`docker-build`, `docker-serve`, `docker-run`, `compose-up`, `compose-down`).
- README: quickstart A (uv, just, what is needed) and B (Docker build/run, CLI in the container, compose); executed step by step in a fresh copy of the project.
- Backlog: pipeline (lint + test) ticked as green on the server, as confirmed by the team.

## Decision
Adapted: registry and tag chosen by Carlo after the agent's question. Build tool chosen by the agent after local tests: Kaniko (archived) because Buildah fails without privileges and Docker-in-Docker needs a privileged runner.

## Agent mistakes or rejected proposals
- First choice Buildah did not work unprivileged (`unshare(CLONE_NEWUSER)`); one retry printed "buildah OK" only because of a shell pipe (`tail`), not because it worked – noticed from the error lines above it.
- Test harness: an unquoted variable is not split into words in zsh, so the first simulation of the CI job never started; fixed with `${=…}`.
- A pointless `sed -i` that replaced a Dockerfile line with itself (against our rule "no blind text replacement"); checked that the file was unchanged.
- The first README test of the CLI example used extra options for speed; repeated with the exact README commands.

## Reflection
Everything around the registry is only simulated locally: whether the project's registry is enabled and whether the GitLab runner allows Kaniko shows only the first press of the button. Kaniko is archived upstream – a known risk (no security fixes) accepted for now. The image is built for the runner's architecture only (no multi-arch).

## Files changed
`Dockerfile`, `compose.yaml`, `.dockerignore` (new), `.gitlab-ci.yml`, `justfile`, `README.md`, `docs/specs/10-container.md` (new), `docs/{backlog,architektur,steckbrief,tagebuch}.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
