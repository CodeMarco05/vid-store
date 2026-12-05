# vidstore

Speichert jede Datei als mp4-Video aus Pixelrastern und stellt sie bitgenau wieder her (Projekt WP057 "Software mit KI entwickeln"). Status: `encode`, `decode`, `verify`, `info` und `presets` funktionieren (H.264-mp4, Fehlerkorrektur, Selbstprüfung), auch mit Trägerfilm (`--carrier`). Auf Plattformgröße verkleinerte Videos (z. B. 1080p als 720p/480p) werden erkannt und zurückskaliert. `just serve` startet eine lokale Weboberfläche auf `http://localhost:3000`; alles läuft auch als Container. Offen: Test mit echtem Plattform-Upload (Story 6), persistente Daten.

Konzept und Architektur: [`docs/projekt-briefing.md`](docs/projekt-briefing.md), [`docs/architektur.md`](docs/architektur.md).

## Schnellstart A: lokal mit uv

**Voraussetzungen**
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (≥ 0.11; verwaltet Python und alle Pakete), z. B. `brew install uv` oder `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [just](https://just.systems/) (≥ 1.27, wegen Befehlsgruppen), z. B. `brew install just` oder `uv tool install rust-just`
- Python 3.13 muss **nicht** vorher installiert sein: uv lädt es bei Bedarf (`.python-version`).
- **Kein** ffmpeg nötig: PyAV bringt die ffmpeg-Bibliotheken mit (auch für die Tests).

**Einrichten und starten**
```
git clone https://gitlab2.nordakademie.de/marco-brandt/softwareentwicklung-pp.git
cd softwareentwicklung-pp
just setup                 # = uv sync: Python 3.13 + alle Abhängigkeiten genau nach uv.lock in .venv/
just check                 # Lint, Typen, Architekturregeln, schnelle Tests (wie in CI)
uv run vidstore --help     # die Kommandozeile (oder: just run --help)
just serve                 # Weboberfläche auf http://localhost:3000 (anderer Port: just serve --port 8080)
```
Ohne just geht alles auch direkt mit uv: `uv sync`, `uv run vidstore serve`, `uv run pytest -m "not slow"`.

## Schnellstart B: mit Docker

**Voraussetzung:** Docker (Docker Desktop oder Engine mit Compose v2). uv, Python und just sind dafür nicht nötig.

```
docker build -t vidstore:local .                               # Image bauen
docker run --rm --init -p 127.0.0.1:3000:3000 vidstore:local   # Weboberfläche auf http://localhost:3000, Strg+C beendet
```
Kommandozeile im Container, Dateien aus dem aktuellen Ordner:
```
docker run --rm -v "$PWD:/data" -w /data vidstore:local encode daten.zip daten.mp4
docker run --rm -v "$PWD:/data" -w /data vidstore:local decode daten.mp4 zurueck.zip
```
Mit Docker Compose (im Hintergrund, anderer Port mit `VIDSTORE_PORT=8080`):
```
docker compose up --build -d     # starten
docker compose down              # stoppen, hochgeladene Dateien sind dann weg
```
Kurzformen: `just docker-build`, `just docker-serve [PORT]`, `just docker-run encode …`, `just compose-up`, `just compose-down`.

Der Port wird nur auf `127.0.0.1` veröffentlicht, also nur von diesem Rechner aus erreichbar. Das Image läuft ohne Root-Rechte, enthält nur das fertige Programm (keine Quellen, kein uv) und prüft sich per Health-Check.

## Befehle
`just` ohne Argument listet alle Befehle, gruppiert. `just` immer im Projektordner aufrufen: relative Pfade gelten von dort, und `decode` ohne OUTPUT schreibt dorthin.

| Gruppe | Befehle |
|---|---|
| Weboberfläche | `just serve` (http://localhost:3000, anderer Port: `just serve --port 8080`; Grenzen: `--max-upload-mb`, `--max-workspace-mb`, `--max-disk-mb`): Dateien hochladen, mit allen Optionen umwandeln, decodieren, prüfen, herunterladen; alles liegt in einem temporären Ordner, der beim Beenden gelöscht wird |
| 1 Video | `just video IN OUT.mp4`, `video-youtube`, `video-color`, `video-4k`, `decode VIDEO [OUT]`, `verify IN VIDEO`, `info IN`, `presets`, `run …` (beliebiger `vidstore`-Befehl) |
| 2 Trägerfilm | `just transform IN OUT.mp4`, `transform-color`, `transform-subtle` (Stärke 16), `transform-strong` (64), `transform-youtube`; Film: `sample/carrier.mp4` oder `CARRIER=film.mp4 just transform …` |
| 3 Vorführung | `just showcase-all` (alle Beispiele: erzeugt Beispieltext und -film in `sample/`, codiert, decodiert, vergleicht mit `cmp`; ca. 1,5 min), einzeln `showcase-video`, `showcase-transform`, `showcase-strength` …; `sample-text`, `sample-film` |
| 4 Entwicklung | **`just check`** (Lint, Typen, Architekturregeln, schnelle Tests – lokal wie in CI), `setup`, `test`, `test-all`, `coverage`, `fmt`, `clean` |
| 5 Container | `docker-build`, `docker-serve [PORT]`, `docker-run …`, `compose-up`, `compose-down` |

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

Stufe `build` (nur **manuell**): In GitLab unter *Build › Pipelines* beim Job `build-image` auf ▶ klicken (erst möglich, wenn `lint` und `test` grün sind). Der Job baut das `Dockerfile` mit Kaniko (kein privilegierter Runner nötig) und lädt es in die Container Registry des Projekts als `registry…/softwareentwicklung-pp:<kurzer Commit-Hash>` (z. B. `:bfa48b1c`). Anmeldung über die eingebauten Job-Zugangsdaten; die Registry muss für das Projekt eingeschaltet sein. Danach: `docker pull <Registry-Pfad>:<Hash>`.

## Definition of Done
Eine Story ist fertig, wenn
- [ ] alle Akzeptanzkriterien erfüllt und durch Tests belegt sind,
- [ ] `just check` grün ist (lokal und in CI),
- [ ] beide Teammitglieder den Code gelesen haben und erklären können,
- [ ] verworfene oder angepasste Agent-Vorschläge notiert sind,
- [ ] Steckbrief, Backlog und Architektur noch stimmen oder aktualisiert wurden.

## Projektstruktur
`src/vidstore/{domain,codec,video,service,cli,web}`, `tests/` spiegelt die Schichten, `Dockerfile`/`compose.yaml` für den Container, `docs/` enthält Steckbrief, Backlog, Architektur, Specs und Tagebuch, `project-course/` das laufende Arbeitsprotokoll.
