# Projektdokumentation – vidstore

**Team:** Marco Brandt, Carlo Derouaux · **Stand:** 2026-12-06 · Abschnitte tragen die verantwortliche Person. Das ist eine Übersicht, die auf die ausführlichen Dokumente verweist. Die Reflexion des KI-Einsatzes steht je Person in `docs/reflexion-<nachname>.md`, der Verlauf im Tagebuch `docs/tagebuch.md`.

## 1. Ziel und Ergebnis (Autor: Marco Brandt)
vidstore speichert jede Datei als mp4-Video aus Pixelrastern und stellt sie bitgenau wieder her, auch nach einer verlustbehafteten Neukodierung. Bedienung über die Kommandozeile (`encode`, `decode`, `verify`, `info`, `presets`), eine lokale Weboberfläche (`just serve`) und ein Container-Image. Zielgruppe, Scope und Kriterien-Check: `docs/steckbrief.md`. Technische Beschreibung: Ende des `README.md`.

## 2. Vorgehen und Zusammenarbeit (Autor: Marco Brandt)
Spec-getrieben: klären, Spec (`docs/specs/`), Tests (rot), Code, `just check`, Mutationsprobe, Dokumentation. Pro Schritt ein Eintrag in `project-course/` und im Tagebuch. Commits laufen unter dem Namen der jeweiligen Person. Regeln für den Agenten: `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`.

## 3. Architektur (Autor: Carlo Derouaux)
Schichten `domain`, `codec`, `video`, `service`, `cli`, `web`, die Abhängigkeiten werden mit import-linter erzwungen. Stack, Skizze und Entscheidungsprotokoll mit den Alternativen: `docs/architektur.md`. Ausgangskonzept: `docs/projekt-briefing.md`.

## 4. Umsetzung nach Stories
| Story | Inhalt | Spec | Autor (Commits) |
|---|---|---|---|
| 1 | Chunking, Frame-Nachricht | 01 | Marco |
| 2 | Fehlerkorrektur (Reed-Solomon) | 02 | Marco (Spec), Carlo (Code) |
| 0, 4, 5, 7 | CLI, Pipeline, Presets, `verify`/`info` | 03, 06 | Carlo (CLI), Marco (Video, Umwandlung) |
| 3 | Raster, Strom (BOOT/META/DATA) | 04, 05 | Marco (Raster), Carlo (Strom) |
| 10 | Trägerfilm | 07 | Marco |
| 8 | Rückskalierung | 08 | Carlo |
| 12 | Weboberfläche | 09 | Marco |
| 9 | Container, Compose, Image-Build | 10 | Carlo |
| 13 | Härtung S1–S7 | 11 | Marco (S3–S5, Analyse), Carlo (S1, S2, S6, S7) |
| 11 | Parallelisierung (nur Versuch) | – | Marco |

Status je Story, Haken und bewusst Gestrichenes: `docs/backlog.md`. Commit-Bezüge je Schritt: `docs/tagebuch.md`.

## 5. Tests und Qualität (Autor: Carlo Derouaux)
Eine Befehlskette: `just check` (Lint mit ruff, mypy strict, import-linter, schnelle Tests); `just test-all` zusätzlich mit den langsamen Tests. Tests werden vor dem Code aus der Spec abgeleitet (Grenzwerte, ungültige Eingaben, Property-Tests mit Hypothesis); nach jedem Schritt eine Mutationsprobe mit gezielt eingebauten Fehlern. Stand beim Abschluss: 823 Tests grün, 6 Architekturregeln eingehalten. Die Pipeline in GitLab (`.gitlab-ci.yml`) führt Lint und Tests bei jedem Push aus.

## 6. Sicherheit und Lizenzen (Autor: Marco Brandt)
Gemessene Sicherheits- und Stabilitätsanalyse: `docs/sicherheit.md` (7 Befunde, alle im Produkt behoben, Spec 11). Im Produkt sichtbar: Zählen statt Auflisten fehlender Bilder, Grenzen für Uploads, Ergebnisse und Datenträger, begrenzte Warteschlange, abbrechbare Aufträge, Steuerzeichen in Dateinamen, keine Tracebacks. Bewusst nicht aufgenommen (Begründung dort): Zugriff durch fremde Webseiten und `--host`-Warnung, weil die Oberfläche nur lokal läuft.
Lizenzen: PyAV (BSD-3) bündelt FFmpeg mit libx264 (GPL). Für die Weitergabe des Container-Images ist das rechtlich **nicht** geprüft; offen vermerkt in `docs/steckbrief.md` und `docs/architektur.md`.

## 7. Offene Punkte und Grenzen (Autoren: beide)
- Die Specs 01–11 sind umgesetzt, aber noch nicht von beiden Personen freigegeben (Namen und Datum fehlen in jeder Spec).
- Das Kurskriterium „persistente Daten“ ist nicht erfüllt: vidstore ist zustandslos (`docs/steckbrief.md`, `docs/projekt-briefing.md` §9).
- Der echte Upload bei YouTube, WhatsApp und Instagram wurde am 2026-12-06 extern von Marco durchgeführt; es funktionierte auf allen drei Plattformen wie gewollt. Es gibt dafür keinen automatischen Test im Repository, nur Messungen (Backlog Story 6).
- Der erste Lauf des manuellen CI-Jobs `build-image` in GitLab wurde nicht beobachtet; Kaniko ist archiviert.
- Parallelisierung wurde gemessen (bis 1,7×), aber nicht übernommen (Backlog Story 11).
