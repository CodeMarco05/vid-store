# vidstore

Speichert jede Datei als mp4-Video aus Pixelrastern und stellt sie bitgenau wieder her (Projekt WP057 "Software mit KI entwickeln"). Status: Walking Skeleton (nur `hello`).

Konzept und Architektur: [`docs/projekt-briefing.md`](docs/projekt-briefing.md), [`docs/architektur.md`](docs/architektur.md).

## Voraussetzungen
[uv](https://docs.astral.sh/uv/) und [just](https://just.systems/). Python 3.13 installiert uv bei Bedarf selbst. Für die langsamen Kompressionstests (`just test-all`) zusätzlich die `ffmpeg`-CLI (z. B. `brew install ffmpeg`); das Programm selbst braucht sie nicht, PyAV bringt ffmpeg mit.

## Befehle
| Zweck | Befehl |
|---|---|
| Einrichten | `just setup` |
| Starten | `just run hello Ada` oder `uv run vidstore hello Ada` |
| Tests | `just test` (schnell), `just test-all` (alle) |
| **Alles prüfen** (Lint, Typen, Architekturregeln, Tests – lokal wie in CI) | `just check` |
| Formatieren | `just fmt` |

`just` ohne Argument listet alle Befehle.

## CI (GitLab)
`.gitlab-ci.yml` läuft bei jedem Push (Branches, Tags, Merge Requests; ohne doppelte Pipelines) auf dem Docker-Runner mit dem Tag `build`: Stufe `lint` (`just lint types arch`) und Stufe `test` (`just test-ci`, schnelle Tests mit JUnit-Bericht `report.xml`, im Merge Request sichtbar). Es sind dieselben `just`-Rezepte wie bei `just check`. `uv.lock` wird in CI nicht verändert (`UV_FROZEN`): passt es nicht zu `pyproject.toml`, schlägt die Pipeline fehl. Die langsamen Tests (`just test-all`, brauchen ffmpeg) laufen noch nicht in CI.

## Definition of Done
Eine Story ist fertig, wenn
- [ ] alle Akzeptanzkriterien erfüllt und durch Tests belegt sind,
- [ ] `just check` grün ist (lokal und in CI),
- [ ] beide Teammitglieder den Code gelesen haben und erklären können,
- [ ] verworfene oder angepasste Agent-Vorschläge notiert sind,
- [ ] Steckbrief, Backlog und Architektur noch stimmen oder aktualisiert wurden.

## Projektstruktur
`src/vidstore/{domain,codec,video,cli}`, `tests/` spiegelt die Schichten, `docs/` enthält Steckbrief, Backlog, Architektur, Specs und Tagebuch, `project-course/` das laufende Arbeitsprotokoll.
