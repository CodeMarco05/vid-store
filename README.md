# vidstore

Speichert jede Datei als mp4-Video aus Pixelrastern und stellt sie bitgenau wieder her (Projekt WP057 "Software mit KI entwickeln"). Status: `encode`, `decode`, `verify`, `info` und `presets` funktionieren (H.264-mp4, Fehlerkorrektur, Selbstprüfung), auch mit Trägerfilm (`--carrier`). Auf Plattformgröße verkleinerte Videos (z. B. 1080p als 720p/480p) werden erkannt und zurückskaliert. `just serve` startet eine lokale Weboberfläche auf `http://localhost:3000`. Offen: Test mit echtem Plattform-Upload (Story 6), persistente Daten.

Konzept und Architektur: [`docs/projekt-briefing.md`](docs/projekt-briefing.md), [`docs/architektur.md`](docs/architektur.md).

## Voraussetzungen
[uv](https://docs.astral.sh/uv/) und [just](https://just.systems/) (≥ 1.27, wegen Befehlsgruppen). Python 3.13 installiert uv bei Bedarf selbst. Eine ffmpeg-Installation ist nicht nötig: PyAV bringt ffmpeg mit, auch für die langsamen Tests.

## Befehle
`just` ohne Argument listet alle Befehle, gruppiert. `just` immer im Projektordner aufrufen: relative Pfade gelten von dort, und `decode` ohne OUTPUT schreibt dorthin.

| Gruppe | Befehle |
|---|---|
| Weboberfläche | `just serve` (http://localhost:3000, anderer Port: `just serve --port 8080`): Dateien hochladen, mit allen Optionen umwandeln, decodieren, prüfen, herunterladen; alles liegt in einem temporären Ordner, der beim Beenden gelöscht wird |
| 1 Video | `just video IN OUT.mp4`, `video-youtube`, `video-color`, `video-4k`, `decode VIDEO [OUT]`, `verify IN VIDEO`, `info IN`, `presets`, `run …` (beliebiger `vidstore`-Befehl) |
| 2 Trägerfilm | `just transform IN OUT.mp4`, `transform-color`, `transform-subtle` (Stärke 16), `transform-strong` (64), `transform-youtube`; Film: `sample/carrier.mp4` oder `CARRIER=film.mp4 just transform …` |
| 3 Vorführung | `just showcase-all` (alle Beispiele: erzeugt Beispieltext und -film in `sample/`, codiert, decodiert, vergleicht mit `cmp`; ca. 1,5 min), einzeln `showcase-video`, `showcase-transform`, `showcase-strength` …; `sample-text`, `sample-film` |
| 4 Entwicklung | **`just check`** (Lint, Typen, Architekturregeln, schnelle Tests – lokal wie in CI), `setup`, `test`, `test-all`, `coverage`, `fmt`, `clean` |

Zusätzliche Optionen werden durchgereicht, z. B. `just video daten.zip daten.mp4 --force --fps 24`. `sample/` wird erzeugt und nie eingecheckt.

## Benutzung
```
vidstore encode INPUT OUTPUT.mp4 [--preset bw-hd|bw-4k|color-hd|youtube] [--color 1-3] [--cell-size 4-64]
                                 [--resolution WxH] [--fps 1-60] [--repeat 1-10] [--fec 2-254] [--force] [--no-verify]
                                 [--carrier FILM.mp4] [--strength 8-120]
vidstore decode VIDEO [OUTPUT] [--force]
vidstore verify FILE VIDEO
vidstore info FILE [Profil-Optionen wie bei encode]     # Größe und Dauer vorab berechnen
vidstore presets
```
`vidstore <befehl> --help` zeigt Details und ein Beispiel. Fehler erscheinen als `Error: …` mit Exit-Code 1. Eine Ausgabe überschreibt nie die Eingabe, den Trägerfilm oder das Video, auch nicht mit `--force`. Mit `--carrier` sieht das Video wie der Film aus (1 oder 3 Bit, etwa halbe Kapazität); `decode` braucht den Film nicht.

## CI (GitLab)
`.gitlab-ci.yml` läuft bei jedem Push (Branches, Tags, Merge Requests; ohne doppelte Pipelines) auf dem Docker-Runner mit dem Tag `build`: Stufe `lint` (`just lint types arch`) und Stufe `test` (`just test-ci`, schnelle Tests mit JUnit-Bericht `report.xml`, im Merge Request sichtbar). Es sind dieselben `just`-Rezepte wie bei `just check`. `uv.lock` wird in CI nicht verändert (`UV_FROZEN`): passt es nicht zu `pyproject.toml`, schlägt die Pipeline fehl. Kleine Video-Tests (480×320, PyAV mit gebündeltem ffmpeg) laufen auch in CI; die langsamen Tests (`just test-all`: große Presets, 1-MB-Laufzeit, Neukodierung auf 720p/480p, ca. 50 s) noch nicht.

## Definition of Done
Eine Story ist fertig, wenn
- [ ] alle Akzeptanzkriterien erfüllt und durch Tests belegt sind,
- [ ] `just check` grün ist (lokal und in CI),
- [ ] beide Teammitglieder den Code gelesen haben und erklären können,
- [ ] verworfene oder angepasste Agent-Vorschläge notiert sind,
- [ ] Steckbrief, Backlog und Architektur noch stimmen oder aktualisiert wurden.

## Projektstruktur
`src/vidstore/{domain,codec,video,cli}`, `tests/` spiegelt die Schichten, `docs/` enthält Steckbrief, Backlog, Architektur, Specs und Tagebuch, `project-course/` das laufende Arbeitsprotokoll.
