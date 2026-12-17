# AGENTS.md

Tool-independent instructions for any coding agent in this repo. Keep short. Hard rules need automatic checks; this file only steers softly.
Claude-specific context: `CLAUDE.md`.

## Project
WP057 "Software mit KI entwickeln" – portfolio exam. Team of two. **Candidate idea: vidstore (unconfirmed)** – read `docs/projekt-briefing.md` for concept, layers, flows, rules and lessons.
The human owns architecture, specification and acceptance. The agent proposes, the team decides.

## Structure
```
README.md                 run/test commands + Definition of Done
AGENTS.md / CLAUDE.md     agent instructions
docs/
  projekt-briefing.md       project knowledge base for agent sessions
  steckbrief.md  backlog.md  architektur.md
  specs/<Nr>-<kurzname>.md   one spec per story
  adr/NNN-*.md               optional decision records
.github/copilot-instructions.md
src/    tests/            (stack TBD)
```

## Commands
Stack (see `docs/architektur.md`): Python 3.13, uv, just, Typer, numpy, PyAV (bundled ffmpeg), reedsolo, msgspec; pytest/Hypothesis, ruff, mypy, import-linter.
Available now: `just setup`, `just check` (the one check command: lint+types+architecture+fast tests), `just test-all`, `just fmt`, `uv run vidstore ...`. Keep README and CI identical.

## Architecture rules (adapt to stack once chosen)
- Domain logic is pure and independent of web and DB.
- DB access only in the repository layer; parameterised queries only.
- Money as integer cents / Decimal, never float.
- No new dependencies without discussion; verify each exists, is needed, current, and its licence.
- No empty/blanket catch blocks, no swallowed errors, no `orElse(null)`-style fixes.
- No secrets in code or repo; never read or expose `.env`.
- Validate all input (length, format, range); no stack traces in user-facing errors.

## Workflow
1. Spec first: change spec -> team approves -> tests -> code. A spec with open questions is not approved.
2. Small vertical steps (story = through all layers). Do not generate more than two people can review and explain.
3. **Never modify test files** unless explicitly asked; if a test fails, the spec decides, not a re-prompt.
4. **Never weaken checks** (`@Disabled`, `# noqa`, `skipTests`, `allow_failure`, lowered coverage, looser lint).
5. Do not change files outside the task's scope.
6. Do not commit unless the user says so.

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
- [ ] `docs/projekt-briefing.md`: nur wenn sich Konzept, Struktur, Story-Reihenfolge oder offene Entscheidungen ändern
- [ ] `README.md`: nur bei geänderten Befehlen, Voraussetzungen oder Status
- [ ] `AGENTS.md` / `CLAUDE.md` / `.github/copilot-instructions.md`: nur bei neuen Regeln, Befehlen oder Lehren (kurz halten, keine Widersprüche)
- [ ] `justfile` / `.gitlab-ci.yml` / `pyproject.toml`: bei neuen Befehlen/Abhängigkeiten; Abhängigkeiten vorher prüfen (existiert, nötig, aktuell, Lizenz)
- [ ] Offene Punkte in `CLAUDE.md` pflegen (erledigte streichen, neue ergänzen)

**Autorenschaft:** Vor jedem Schritt wissen, für wen er ist; Commits laufen unter dem Namen der jeweiligen Person, die andere (und das Modell) als `Co-Authored-By`. Zugangsdaten und Identitäten für Commits/Push stehen nur in der lokalen, ignorierten Datei `authors.local.md`; nie in Dateien, Logs, Commit-Texten, Git-Config oder Remote-URLs schreiben.

**Git-Praxis:** Dateien gezielt per Pfad stagen (kein `git add -A`), vor jedem Commit `git status` prüfen; mehrere kleine, thematisch saubere Commits, Reihenfolge nach Autor:in; Arbeitsbranch `dev`, Merge nach `main` macht das Team. Nach jedem Push prüfen, dass keine Tokens in `.git/config` stehen.

## Definition of Done
- [ ] All acceptance criteria met and proven by tests
- [ ] Lint + tests green with one command (locally and CI)
- [ ] Both team members read the code and can explain it
- [ ] Steckbrief, backlog, architecture still correct or updated
