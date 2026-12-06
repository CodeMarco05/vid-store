# CLAUDE.md

Context for Claude Code. Tool-independent rules live in `AGENTS.md` (read it too). Full course requirements: `requirements.md`.

## What this project is
Portfolio exam WP057 "Software mit KI entwickeln" (Nordakademie). A team of two builds a small software product by agent-assisted development. Project phase: weeks 4–8, presentation + live demo in week 9.
Grading: 60 % software project · 30 % documentation with AI reflection (incl. `docs/tagebuch.md`) · 10 % presentation. **Each person is graded individually.**

**Core principle:** the human stays responsible for architecture, specification and acceptance. You propose; the team decides. Never present "the AI did it" as justification.

## What we build
**Candidate idea: `vidstore` (file <-> mp4 video of pixel grids, survives re-encoding). Not yet confirmed by the team.** Full briefing (concept, layers, what lives where, flows, CLI, rules, story order, lessons, open decisions): **`docs/projekt-briefing.md` – read it first.** An earlier attempt at this idea was discarded after feedback; its code/history is deliberately NOT in this repo and must not be copied. Do not start implementing before the team confirms the idea and the persistent-data question (briefing §9). Any idea must have:
1. Persistent data (e.g. SQLite)
2. ≥ 3 testable business rules with edge cases
3. Runs locally: build, test and start with one documented command

Scope: lean and clean beats large and uncontrolled. Core in ~2 weeks, whole thing ~5 weeks. Avoid a plain "Kartei"/Leitner rebuild (lecture example, graded average).
Language: course artifacts (docs) are German; keep file names as in the course. Code identifiers: descriptive and conventional.

## Deliverables (see requirements.md §2)
- By start of week 5 (submitted in Moodle): GitLab repo link, `docs/steckbrief.md`, `docs/architektur.md`.
- Also in repo by week 5: `docs/backlog.md` with MVP line, `.github/copilot-instructions.md`, Definition of Done, walking skeleton (builds/tests/starts with one command, green), `docs/tagebuch.md` with first entries.
- Final: working product, README with run/test commands, `docs/specs/<Nr>-<kurzname>.md` per story, test suite (one command), security analysis reflected in product, documentation with per-person AI reflection, diary as annex, demo.

Templates (already created, still placeholders): `docs/steckbrief.md`, `docs/backlog.md`, `docs/architektur.md`, `docs/tagebuch.md`, `docs/specs/_template.md`.

## How we work (process you must follow)
1. **Spec-driven:** clarify -> spec (`docs/specs/`) -> team approval -> tests -> code. Behaviour changes start in the spec. A spec with open questions is not approved.
2. **Clarify before building:** ask questions (max ten) about target group, functions, rules, scope before proposing solutions. For architecture, name two alternatives and the three biggest risks; the team picks.
3. **Small vertical steps**, story 0 = walking skeleton. Never generate more than two people can review and explain.
4. **Review discipline** for every change: diff first, test files first, new dependencies, error classes (invented APIs, missing edge cases, swallowed errors, adapted tests), check against spec.
5. **Tests encode the spec.** Do not edit test files unless explicitly asked. Never skip/disable/weaken tests, lint or CI.
6. Security: parameterised queries, output escaping, input validation, no secrets/`.env`, check every dependency (exists, needed, current, licence), no stack traces to users.
7. Money as exact amounts, never float.

## Documentation duty (important)
After **each addition/step**, write an entry in `project-course/entries/NNN-<kurzname>.md` (template there) and update the index in `project-course/README.md`: prompt, context, result, decision (adopted/adapted/rejected + why), agent mistakes/rejected proposals, reflection, files changed. Never retroactively polish earlier entries.
Also propose a draft for `docs/tagebuch.md` (the human author writes/approves it under their own name) and, for architecture decisions, a row in the decision log in `docs/architektur.md`.
The diary needs: 2–3 entries/week, author per entry, commit reference, at least one decision deliberately against an agent proposal, concrete reflection on limits of our own project. Point these out when relevant.

## Ablauf pro Schritt und Update-Checkliste (verbindlich)
Jeder Arbeitsschritt (neue Funktion, Entscheidung, Setup) läuft so ab und endet mit der Checkliste. Nichts davon ist optional.

**Ablauf**
1. **Klären:** Ziel, Autor:in des Schritts (Marco oder Carlo) und offene Entscheidungen klären. Fehlende Detailentscheidungen in Docs selbst treffen und kennzeichnen ("vom Agenten getroffen, Team bestätigt noch"); echte Teamentscheidungen (z. B. Idee, Persistenz) nicht eigenmächtig fällen, sondern zurückmelden.
2. **Spec zuerst:** `docs/specs/<Nr>-<kurzname>.md` entwerfen (Format: `docs/specs/_template.md`). Ohne Freigabe beider Mitglieder (Namen + Datum) bleibt sie "Entwurf"; wird trotzdem auf Wunsch implementiert, das offen in Spec, Backlog und Log vermerken.
3. **Tests vor Code:** aus der Spec ableiten (Grenzwerte beidseitig, leere/ungültige Eingaben, erwartete Fehler, Property-Tests), rot sehen, dann implementieren. Nie Tests anpassen, um grün zu werden.
4. **Implementieren:** klein, eigenständig, austauschbar (Protokoll statt feste Kopplung), Schichtregeln einhalten.
5. **Prüfen:** `just check` (Lint, mypy strict, import-linter, Tests) muss grün sein. **Mutationsprobe:** mindestens 3–5 Fehler gezielt einbauen und bestätigen, dass die Tests sie finden; erst prüfen, dass die Änderung wirklich angewendet wurde (auf macOS kein `sed -i` ohne `''`; besser kleines Python-Skript), danach Original wiederherstellen. Dabei **mit `PYTHONDONTWRITEBYTECODE=1` und ohne `__pycache__` laufen lassen**: eine gleich lange Änderung in derselben Sekunde lässt Python sonst veralteten Bytecode ausführen. **Code nie per blindem Textersatz umbauen** (Teilstrings treffen auch andere Namen, z. B. `file.` in `profile.`); danach immer gegen eine Sicherung `diff`en.
6. **Docs aktualisieren (Checkliste unten), dann zurückmelden:** was gebaut, was entschieden, was offen, welche Fehler des Agenten.
7. **Committen nur auf Ansage** (siehe Git-Regeln).

**Update-Checkliste (bei jedem Schritt prüfen, nur Zutreffendes ändern)**
- [ ] `docs/specs/<Nr>-*.md`: Status (Entwurf/umgesetzt/freigegeben), Entscheidungen, Änderungen nach Freigabe
- [ ] `docs/backlog.md`: Story-Haken, Status, Links; Reihenfolge nur nach Teamentscheidung
- [ ] `docs/architektur.md`: Skizze, Schichten/Module, Stack-Tabelle, Befehle, **Entscheidungsprotokoll** (auch abgelehnte Agent-Vorschläge und Alternativen)
- [ ] `docs/steckbrief.md`: Kriterien-Check, Scope, Risiken, **Änderungsprotokoll**
- [ ] `docs/tagebuch.md`: Eintrag (Autor, Story/Commit, an Agent gegeben, Ergebnis, Entscheidung übernommen/angepasst/abgelehnt + wie bemerkt); 2–3 Einträge pro Woche; Commit-Hash nach dem Commit nachtragen, nie rückwirkend glätten
- [ ] `project-course/entries/NNN-*.md` + Index in `project-course/README.md` (Prompt, Kontext, Ergebnis, Entscheidung, Agentenfehler, Reflexion, geänderte Dateien)
- [ ] `docs/projekt-briefing.md`: nur wenn sich Konzept, Struktur, Story-Reihenfolge oder offene Entscheidungen ändern
- [ ] `README.md`: nur bei geänderten Befehlen, Voraussetzungen oder Status
- [ ] `AGENTS.md` / `CLAUDE.md` / `.github/copilot-instructions.md`: nur bei neuen Regeln, Befehlen oder Lehren (kurz halten, keine Widersprüche)
- [ ] `justfile` / `.gitlab-ci.yml` / `pyproject.toml`: bei neuen Befehlen/Abhängigkeiten; Abhängigkeiten vorher prüfen (existiert, nötig, aktuell, Lizenz)
- [ ] Offene Punkte in `CLAUDE.md` pflegen (erledigte streichen, neue ergänzen)
Im Diary/`project-course` **eigene Fehler des Agenten ehrlich festhalten** und mindestens eine bewusste Entscheidung des Teams gegen einen Agent-Vorschlag sichtbar machen, sobald es sie gibt (nichts erfinden).

**Autorenschaft:** Vor jedem Schritt wissen, für wen er ist; Einträge in Log/Tagebuch tragen diese Person als Autor:in. Commits laufen unter dem Namen der jeweiligen Person, die andere (und das Modell) als `Co-Authored-By`. Zugangsdaten und Identitäten für Commits/Push stehen nur in der lokalen, ignorierten Datei `authors.local.md`; nie in Dateien, Logs, Commit-Texten, Git-Config oder Remote-URLs schreiben.

**Git-Praxis:** Dateien gezielt per Pfad stagen (kein `git add -A`), vor jedem Commit `git status` prüfen; mehrere kleine, thematisch saubere Commits, Reihenfolge nach Autor:in; Arbeitsbranch `dev`, Merge nach `main` macht das Team. Nach jedem Push prüfen, dass keine Tokens in `.git/config` stehen.

## Git rules
- **Do not commit, push or stage unless the user explicitly says so.** (The user will say when.)
- When committing: each person commits under their own name; mark the partner with `Co-authored-by:` when working on one machine. Follow the agreed message convention (imperative, `type: description`).
- Record commit hashes in `project-course/` entries and the diary after the commit.

## Open points
- Specs 01–10 (chunking, error correction, CLI, raster, stream, video/pipeline, carrier film, rescaling, web UI, container) are implemented but still unapproved by both members.
- Web UI: Starlette suggests `httpx2` for the TestClient – provenance not checked, still on `httpx`. Not measured: how quickly the page answers while a CPU-heavy job runs (pure-Python Reed-Solomon holds the GIL).
- Container: first run of the manual CI job `build-image` in GitLab not observed yet (registry enabled? runner allows Kaniko?). Kaniko v1.23.2 is archived upstream – replace when a privileged/rootless-capable runner is available.
- Security analysis `docs/sicherheit.md` (2026-12-05): 7 measured findings S1–S7 (backlog Story 13, `docs/specs/11-haertung.md`): S1 (decoder built a list of all missing frames from untrusted sizes/indices) S2 (results/disk not limited), S3 (parallel uploads exceeding the total limit), S4 (unbounded job queue and list), S5 (control characters in stored file names), S6 (CLI tracebacks on OS errors) and S7 (jobs cannot be cancelled) are fixed: all seven findings are done. Remaining from the analysis (low): `BrokenPipeError` when piping, Starlette's temporary upload spool outside the workspace, no job time limit. Cross-site (`Host`/`Origin`/CORS), security headers and a `--host` warning were dropped by team decision (the web UI only runs on localhost). Order of fixes is a team decision.
- MVP path left: Story 6 (real platform re-encoding test), persistent-data criterion; speed-up (Story 11): parallel rendering was measured on 2026-12-06 (encode 1.5x, decode 2.4x, default encode with self-check 1.7x, byte-identical output, see `project-course/entries/023-paralleles-rendern.md`) but not adopted; needs a spec and a team decision.
- Confirm idea + persistent-data criterion (briefing §9), team names, tech stack, build/test/check command, CI (`.gitlab-ci.yml`), README rewrite (currently the GitLab default).
- Week 5–8 handouts not available; re-check security/licence requirements against the week-8 handout.
- Submission deadline for week 5: check Moodle.
