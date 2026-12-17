# vidstore

vidstore speichert jede Datei als mp4-Video und holt sie bitgenau wieder heraus. Das Video besteht aus Bildern mit schwarzen und weißen (oder farbigen) Zellen, die die Bytes der Datei tragen. Es übersteht Neukodierung und Verkleinerung, etwa durch YouTube, WhatsApp oder Instagram. Ein Video kann auch wie ein normaler Film aussehen (`--carrier`). Beim Zurückholen kommt entweder genau die Originaldatei heraus oder eine klare Fehlermeldung, nie eine falsche Datei.

Es gibt eine Kommandozeile (`encode`, `decode`, `verify`, `info`, `presets`) und eine lokale Weboberfläche. vidstore ist ein Experiment (Projekt WP057 „Software mit KI entwickeln“), kein Archiv: Eine Plattform kann Videos löschen oder stärker komprimieren, als die Fehlerkorrektur verkraftet.

## Benutzung

Datei in ein Video verwandeln und zurückholen:
```
vidstore encode daten.zip daten.mp4
vidstore decode daten.mp4 zurueck.zip
```
Weboberfläche: `just serve` und `http://localhost:3000` öffnen (Docker-Variante siehe unten).

Alle Befehle:
```
vidstore encode INPUT OUTPUT.mp4 [--preset bw-hd|bw-4k|color-hd|youtube] [--color 1-3] [--cell-size 4-64]
                                 [--resolution WxH] [--fps 1-60] [--repeat 1-10] [--fec 2-254] [--force] [--no-verify]
                                 [--carrier FILM.mp4] [--strength 8-120]
vidstore decode VIDEO [OUTPUT] [--force]
vidstore verify FILE VIDEO
vidstore info FILE [Profil-Optionen wie bei encode]     # Größe und Dauer vorab berechnen
vidstore presets
```
`vidstore <befehl> --help` zeigt Details und ein Beispiel. Fehler erscheinen als `Error: …` mit Exit-Code 1. Eine Ausgabe überschreibt nie die Eingabe, den Trägerfilm oder das Video, auch nicht mit `--force`. Mit `--carrier` sieht das Video wie der Film aus (1 oder 3 Bit, etwa halbe Kapazität); `decode` braucht den Film nicht. Für Videoplattformen ist `--preset youtube` gedacht.

## Installation A: lokal mit uv

**Voraussetzungen**
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (≥ 0.11; verwaltet Python und alle Pakete), z. B. `brew install uv` oder `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [just](https://just.systems/) (≥ 1.27, wegen Befehlsgruppen), z. B. `brew install just` oder `uv tool install rust-just`
- Python 3.13 muss **nicht** vorher installiert sein: uv lädt es bei Bedarf (`.python-version`).
- **Kein** ffmpeg nötig: PyAV bringt die ffmpeg-Bibliotheken mit (auch für die Tests).

**Einrichten und starten**
```
git clone https://github.com/CodeMarco05/vid-store.git
cd vid-store
just setup                 # = uv sync: Python 3.13 + alle Abhängigkeiten genau nach uv.lock in .venv/
just check                 # Lint, Typen, Architekturregeln, schnelle Tests (wie in CI)
uv run vidstore --help     # die Kommandozeile (oder: just run --help)
just serve                 # Weboberfläche auf http://localhost:3000 (anderer Port: just serve --port 8080)
```
Ohne just geht alles auch direkt mit uv: `uv sync`, `uv run vidstore serve`, `uv run pytest -m "not slow"`.

## Installation B: mit Docker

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

## just-Befehle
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

---

# Technischer Teil

Weiterführende Unterlagen: [`docs/projekt-briefing.md`](docs/projekt-briefing.md), [`docs/architektur.md`](docs/architektur.md), [`docs/steckbrief.md`](docs/steckbrief.md), [`docs/backlog.md`](docs/backlog.md), Specs in [`docs/specs/`](docs/specs/), [`docs/sicherheit.md`](docs/sicherheit.md), [`docs/tagebuch.md`](docs/tagebuch.md).

vidstore macht aus einer beliebigen Datei ein Video, in dem jedes Bild ein Raster aus großen schwarzen/weißen (oder farbigen) Zellen ist. Jede Zelle trägt 1 bis 3 Bit. Weil das Video verlustbehaftet neu kodiert werden darf (z. B. von einer Videoplattform), ist alles mehrfach geschützt, und beim Zurückholen wird nie eine falsche Datei ausgegeben: entweder stimmt sie bitgenau, oder es gibt eine klare Fehlermeldung.

### Ablauf

```
encode:  Datei → Stücke (Chunks) → Nachricht (Header + CRC32) → Reed-Solomon (verschränkt)
              → Bits → Zellen → RGB-Bild → H.264 (libx264, CRF 18, yuv420p) → <out>.mp4.part
              → Selbstprüfung (das neue Video wird decodiert, sha256 verglichen) → atomar umbenannt
decode:  mp4 → Bilder → (Größe suchen, ggf. zurückskalieren) → Zellen lesen → Reed-Solomon → CRC32
              → Datei-Stücke in <out>.part → Größe und sha256 prüfen → atomar umbenannt
```

Geschrieben wird immer in eine `.part`-Datei, die erst nach bestandener Prüfung per `os.replace` an ihren Platz kommt. Bei jedem Fehler (auch Abbruch) wird sie gelöscht, eine vorhandene Ausgabedatei bleibt unverändert. Die Eingabe wird in Stücken gelesen und Bild für Bild verarbeitet, der Speicherbedarf hängt nicht von der Dateigröße ab.

### Aufbau des Videos

`BOOT × 4 | META × m | DATA × d`, und jedes dieser Bilder wird `repeat`-mal hintereinander gezeigt (bei `youtube` 2-mal; eine beschädigte Kopie wird durch die andere ersetzt).

| Teil | Inhalt |
|---|---|
| **BOOT** | feste Darstellung (1 Bit, Zelle 16, 32 Paritätsbytes), damit der Decoder die Einstellungen ohne Vorwissen lesen kann. 13 Byte: Formatversion, Farbtiefe, Zellgröße, fps, Wiederholung, Parität, Breite, Höhe, Zahl der META-Bilder, Flags (Trägerfilm) |
| **META** | Dateiname, Größe und sha256 als msgpack (ein Name mit Pfadtrenner, `.`/`..` oder Steuerzeichen wird beim Encode und beim Decode abgelehnt) |
| **DATA** | die Datei, in Stücke gleicher Größe geteilt; das letzte ist kürzer |

Jedes Bild enthält genau eine **Nachricht** fester Größe: `Sync 0xA5 · Typ · Index · Länge · CRC32 der Nutzdaten` (14 Byte Header, Big-Endian), dann die Nutzdaten, mit Nullen aufgefüllt. Das Sync-Byte stellt sicher, dass ein leeres weißes oder schwarzes Bild nie als gültige Nachricht durchgeht.

### Das Bild (Raster)

- Ein Ring aus einer Zelle um das Bild ist ein Schachbrett; innen liegen die Datenzellen zeilenweise von oben links, MSB zuerst. Bit 1 = dunkel.
- 1 Bit: schwarz/weiß. 2 Bit: vier Graustufen (255/170/85/0; bei Kontrastverlust nicht robust). 3 Bit: je ein Bit pro Farbkanal (8 Farben).
- Gelesen wird der **Mittelwert des inneren Quadrats** jeder Zelle (der Rand von `Zelle/4` Pixeln wird ignoriert, dort sitzen die Kompressionsartefakte) und mit der Schwelle 128 entschieden. Größere Zellen sind robuster, tragen aber weniger Daten.
- Nutzdaten je Bild (nach Abzug von Parität und Header), 30 Bilder pro Sekunde:

| Preset | Auflösung | Bit | Zelle | Wdh. | Parität | Nutzbytes/Bild | Datenrate |
|---|---|---|---|---|---|---|---|
| `bw-hd` (Standard) | 1920×1080 | 1 | 8 | 1 | 32 | 3430 | ≈ 103 KB/s |
| `bw-4k` | 3840×2160 | 1 | 8 | 1 | 32 | 13983 | ≈ 420 KB/s |
| `color-hd` | 1920×1080 | 3 | 8 | 1 | 32 | 10352 | ≈ 310 KB/s |
| `youtube` | 1920×1080 | 1 | 16 | 2 | 64 | 688 | ≈ 10 KB/s |

Zum Vergleich gemessen (1 MB, `bw-hd`, ein Prozess, 10 Kerne): Encode samt Selbstprüfung ≈ 17,5 s, Decode ≈ 7,6 s.

### Fehlerschutz in mehreren Stufen

1. **Reed-Solomon** (Bibliothek `reedsolo`): Blöcke von höchstens 255 Byte, davon `Parität` Prüfbytes; je Block werden bis zu `Parität/2` falsche Bytes korrigiert. Die Blöcke werden **verschränkt**, ein zusammenhängender Schaden (ein Kompressionsblock) trifft so viele Blöcke ein wenig statt einen ganz. Ist ein Block nicht mehr zu retten, scheitert das Bild laut.
2. **CRC32** je Nachricht fängt die seltene Fehlkorrektur, **Sync-Byte** und Typ prüfen, dass es überhaupt eine vidstore-Nachricht ist.
3. **Wiederholung:** ist eine Kopie unlesbar, springt die nächste ein.
4. **Reihenfolge und Lücken:** fehlende, doppelte oder vertauschte Bilder werden erkannt und beim Namen genannt („missing data frames: 5, 6 …“); ein Bild mit gleichem Index, aber anderem Inhalt ist ein Fehler.
5. **sha256 und Größe** der ganzen Datei am Ende. Erst wenn alles stimmt, wird die Ausgabe angelegt.

### Besondere Fälle

- **Verkleinerte Videos:** Plattformen liefern oft 720p oder 480p. Der Decoder probiert in den ersten drei Bildern zusätzlich die üblichen Größen mit gleichem Seitenverhältnis (4K bis 360p, dazu vier 4:3-Größen), nimmt eine nur an, wenn die im BOOT gespeicherte Größe dazu passt, und skaliert danach jedes Bild bilinear (numpy) auf die Originalgröße zurück. Das Original muss eine dieser Standardgrößen sein.
- **Trägerfilm (`--carrier`):** Je zwei benachbarte Zellen tragen ein Bit: links `Mitte + Stärke`, rechts `Mitte − Stärke` (Mitte = Farbe des Films an dieser Stelle). Gelesen wird nur `links − rechts > 0`, der Film wird zum Decodieren nicht gebraucht. Der Film wird auf die Größe zugeschnitten, nach Zeitstempel auf die Bildrate abgebildet und wiederholt. Die Kapazität halbiert sich ungefähr; Graustufen sind hier nicht erlaubt.
- **Ausgabeschutz:** die Ausgabe ist nie die Eingabe, der Trägerfilm oder das Video, auch nicht mit `--force` oder über einen Symlink.

### Programmaufbau

```
cli (Typer)      web (FastAPI + Seite)        ← zwei Oberflächen, kennen sich nicht
        \            /
         service        Prüfung der Pfade, VideoTranscoder (.part, Selbstprüfung, Fortschritt)
        /          \
   codec (numpy)    video (PyAV)               Bilder ↔ Bytes   |   Bilder ↔ mp4, Trägerfilm
        \          /
          domain        reine Fachlogik: Profile, Kapazität, Chunking, Header, Reed-Solomon, Fehlerklassen
```

Die Schichten dürfen nur nach unten abhängen; `import-linter` erzwingt das bei jedem `just check` (zum Beispiel: `domain` kennt weder Bilder noch Video, nur `video` importiert PyAV). Austauschbare Teile sind hinter Protokollen versteckt (`Chunker`, `ErrorCorrector`, `Transcoder`), damit Tests ohne echtes Video auskommen.

### Weboberfläche (`just serve`)

- Eine FastAPI-Anwendung mit statischer Seite (reines HTML/CSS/JS, kein Build-Schritt, Schrift Courier Prime). Sie lauscht standardmäßig nur auf `127.0.0.1`.
- Alle Dateien liegen in einem **temporären Ordner** unter zufälligen IDs (der Dateiname ist nur ein Datenfeld) und werden beim Beenden gelöscht.
- Umwandeln, Decodieren und Prüfen laufen als **Aufträge** in einem Arbeits-Thread nacheinander. Die Seite fragt jede Sekunde Status, Fortschritt und geschätzte Restzeit ab; Aufträge sind abbrechbar.
- API: `GET /api/presets`, `GET/POST /api/files`, `GET/DELETE /api/files/{id}`, `POST /api/info`, `GET/POST /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs/{id}/cancel`. Fehler kommen immer als `{"error": "…"}`, nie als Stacktrace.

### Sicherheit und Grenzen

- Was aus einem Video kommt, ist fremde Eingabe: Namen, Größen und Indizes werden geprüft, und große Angaben im Video erzeugen keine großen Listen im Speicher.
- Grenzen der Weboberfläche: je Upload 1 GB, alle Uploads 2 GB, alle Dateien zusammen 8 GB (`--max-upload-mb`, `--max-workspace-mb`, `--max-disk-mb`), mindestens 256 MB freier Platz, höchstens 20 wartende Aufträge; Uploads brauchen eine `Content-Length`.
- Das Container-Image läuft ohne Root-Rechte, `compose.yaml` veröffentlicht den Port nur lokal.
- Die Messungen und die behobenen Befunde stehen in [`docs/sicherheit.md`](docs/sicherheit.md).
- vidstore ist ein Experiment, kein Archiv: Eine Plattform kann Videos löschen oder stärker komprimieren, als die Fehlerkorrektur verkraftet. Dann scheitert das Decodieren laut, es gibt keine falsche Datei.

### CI (GitLab)
`.gitlab-ci.yml` läuft bei jedem Push (Branches, Tags, Merge Requests; ohne doppelte Pipelines) auf dem Docker-Runner mit dem Tag `build`: Stufe `lint` (`just lint types arch`) und Stufe `test` (`just test-ci`, schnelle Tests mit JUnit-Bericht `report.xml`, im Merge Request sichtbar). Es sind dieselben `just`-Rezepte wie bei `just check`. `uv.lock` wird in CI nicht verändert (`UV_FROZEN`): passt es nicht zu `pyproject.toml`, schlägt die Pipeline fehl. Kleine Video-Tests (480×320, PyAV mit gebündeltem ffmpeg) laufen auch in CI; die langsamen Tests (`just test-all`: große Presets, 1-MB-Laufzeit, Neukodierung auf 720p/480p, ca. 50 s) noch nicht.

Stufe `build` (nur **manuell**): In GitLab unter *Build › Pipelines* beim Job `build-image` auf ▶ klicken (erst möglich, wenn `lint` und `test` grün sind). Der Job baut das `Dockerfile` mit Kaniko (kein privilegierter Runner nötig) und lädt es in die Container Registry des Projekts als `registry…/softwareentwicklung-pp:<kurzer Commit-Hash>` (z. B. `:bfa48b1c`). Anmeldung über die eingebauten Job-Zugangsdaten; die Registry muss für das Projekt eingeschaltet sein. Danach: `docker pull <Registry-Pfad>:<Hash>`.

### Definition of Done
Eine Story ist fertig, wenn
- [ ] alle Akzeptanzkriterien erfüllt und durch Tests belegt sind,
- [ ] `just check` grün ist (lokal und in CI),
- [ ] beide Teammitglieder den Code gelesen haben und erklären können,
- [ ] verworfene oder angepasste Agent-Vorschläge notiert sind,
- [ ] Steckbrief, Backlog und Architektur noch stimmen oder aktualisiert wurden.

### Projektstruktur
`src/vidstore/{domain,codec,video,service,cli,web}`, `tests/` spiegelt die Schichten, `scripts/` erzeugt Beispieldaten für `just showcase-*`, `Dockerfile`/`compose.yaml` für den Container, `docs/` enthält Steckbrief, Backlog, Architektur, Specs und Tagebuch, `project-course/` das laufende Arbeitsprotokoll.
