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

## Definition of Done
Eine Story ist fertig, wenn
- [ ] alle Akzeptanzkriterien erfüllt und durch Tests belegt sind,
- [ ] `just check` grün ist (lokal und in CI),
- [ ] beide Teammitglieder den Code gelesen haben und erklären können,
- [ ] verworfene oder angepasste Agent-Vorschläge notiert sind,
- [ ] Steckbrief, Backlog und Architektur noch stimmen oder aktualisiert wurden.

## Projektstruktur
`src/vidstore/{domain,codec,video,cli}`, `tests/` spiegelt die Schichten, `docs/` enthält Steckbrief, Backlog, Architektur, Specs und Tagebuch, `project-course/` das laufende Arbeitsprotokoll.
