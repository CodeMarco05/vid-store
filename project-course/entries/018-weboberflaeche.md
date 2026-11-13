# 018 – Web UI (`just serve`): workspace, jobs, typewriter theme

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 12 (new); `docs/specs/09-weboberflaeche.md` (draft, implemented)
- **Commit / MR:** – (not committed; team evaluates first, no push)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Okay as a new feature now. For better usability, i want that with "just serve" a website is spun up and this works as a webserver. So i have a temporary directory where the files are saved, which is gone when the programm exits. I want to be able to upload files, download files etc. And i need an ui where i have all the needed settings for transforming. First show me a plan on what you want to do and how we should build this. (it should then run on localhost:3000)

(Agent answered with a plan: architecture, API, UI, security, tests, 7 steps, three framework options, three risks, five open decisions.)

> alright build this exactly like that please. The themeing should have a typewriter kind of font. Download one and put the ttf file into the web directory so we can bundle it later. then also the theming should be like the hermes webseite, [screenshot of the Hermes Agent website]

During the step:
> Dont push jet we will evaluate if ti works etc
> 500mb per file, increase this to 1gb please
> All input options should be represented in the web ui with sensible defaults.
> With just server there should be a paramter --port where i can set a port instead of the default
> Is there a way in the jobs section to show how long it is still running with a time and progress or so

## Context given
The plan, CLI options, `service`/`codec`/`video` modules, a screenshot of the reference website.

## Result
- Plan first (FastAPI vs Starlette vs stdlib, risks, decisions); Marco took the recommendations and changed the upload limit to 1 GB.
- Spec 09, then: `service/` refactor (pipeline + transcoder out of `cli/`, import paths in tests only), `web/workspace.py`, `web/jobs.py`, `web/server.py`, page (`index.html`, `style.css`, `app.js`), `vidstore serve`, `just serve [--port N]`.
- Dependencies checked before use: fastapi (MIT), uvicorn (BSD-3), python-multipart (Apache-2.0), httpx dev (BSD-3).
- Font: Courier Prime (SIL OFL 1.1) downloaded from the official Google Fonts repository into an isolated folder, checked as TrueType, bundled with its licence in `web/static/fonts/`.
- Theme in the style of the reference (electric blue, off-white, uppercase spaced navigation, big headline, light primary and translucent secondary buttons, navy panels) with own content and own line art, no logos or images of the reference.
- All CLI options in the form with defaults from the preset; output names for encode and decode.
- 75 new tests (workspace, jobs, API incl. real encode/decode/verify and carrier, serve lifecycle, CLI options); 568 fast tests green; 6 import contracts.
- Real run: `just serve`, upload → encode → decode → download identical via curl; Ctrl+C removes the workspace; screenshot of the page checked.

## Decision
Adopted with Marco's changes (1 GB limit, all options in the UI, `--port`). Not committed or pushed: the team evaluates first. Progress display answered as a proposal, not built yet.

## Agent mistakes or rejected proposals
- **Sent SIGINT to the wrong process:** to stop the test server, the agent took the first process on port 3000 – a network helper of the user's own Chrome (which had the page open), not the server. Chrome restarts that helper; the server kept running. Afterwards only the listening process was targeted (`lsof -sTCP:LISTEN`).
- Startup lines were buffered when not run in a terminal, so the address and the workspace folder did not appear in the log; fixed with `flush=True`.
- Test setup: the carrier film in an API test was bigger than the tiny test upload limit; made smaller.
- Ruff: one docstring line too long.
- Starlette 1.x recommends `httpx2` for its TestClient; the agent did not install an unknown package (typosquatting risk) and left it as an open question.
- **Mutation probe (13 mutations):** 12 caught; "remove a half-written result after a failed job" was untested because the service cleans up itself. A test with a deliberately leaky transcoder was added, then caught.

## Reflection
The web UI is a usability feature, not a course criterion; it deliberately stores nothing, so the persistent-data criterion is still open. The page's JavaScript has no automated tests (only delivery and a screenshot), so UI regressions would only be seen by hand. Jobs show elapsed time but no progress yet.

## Files changed
`pyproject.toml`, `uv.lock`, `src/vidstore/service/` (moved from `cli/`: `pipeline.py`, `transcoder.py`; new `__init__.py`), `src/vidstore/cli/app.py`, `src/vidstore/domain/profiles.py` (`LIMITS`), `src/vidstore/web/` (new: `server.py`, `workspace.py`, `jobs.py`, `static/`), `justfile`, `tests/web/` (new), `tests/service/` (new), `tests/cli/{test_cli,test_cli_carrier,test_transcoder}.py` (imports), `docs/specs/09-weboberflaeche.md` (new), `docs/{backlog,architektur,steckbrief,tagebuch}.md`, `README.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
