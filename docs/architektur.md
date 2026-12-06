# Architektur – vidstore

**Stand:** 2026-11-13 · **Status:** Entwurf, mit Agent (Claude) erstellt; vom Team zu bestätigen. Implementiert: `domain/` (`chunking.py`, `header.py`, `fec.py`, `profiles.py`, `capacity.py`, `errors.py`) und `cli/` (`app.py`, `pipeline.py`). `codec/grid.py` (Raster), `codec/stream.py` + `domain/records.py` (Strom), `video/` (PyAV-Writer/-Reader, Trägerfilm-Quelle), `codec/carrier.py` (Zellpaare), `codec/rescale.py` (Auflösungssuche), `service/` (gemeinsame Anwendungsfälle: `pipeline.py`, `transcoder.py`) und `web/` (lokale Weboberfläche, `vidstore serve`). Hintergrund und Abläufe: `docs/projekt-briefing.md`.

vidstore ist ein Kommandozeilenwerkzeug mit optionaler lokaler Weboberfläche: Eine Datei wird als mp4-Video aus Pixelrastern gespeichert und bitgenau wieder hergestellt, auch nach verlustbehafteter Neu-Kodierung. Es gibt keinen Zustand zwischen Läufen: Eingabe ist ein Dateipfad, Ausgabe ein Dateipfad; die Weboberfläche arbeitet in einem temporären Ordner, der beim Beenden gelöscht wird.

## Skizze

```mermaid
flowchart TD
    User([Nutzer / Terminal]) --> CLI
    Browser([Browser, localhost:3000]) --> Web
    subgraph vidstore
      CLI["cli<br/>Typer-Befehle, Meldungen, startet serve"]
      Web["web<br/>FastAPI, temporärer Arbeitsordner, Aufträge, Seite"]
      Service["service<br/>pipeline.py (Prüfungen, Port), transcoder.py (Umwandlung)"]
      Codec["codec<br/>Bytes <-> Pixelraster (numpy), stream.py"]
      Video["video<br/>PyAV-Adapter: writer, reader, carrier"]
      Domain["domain<br/>Profile, Kapazität, Chunking, Header, CRC, Reed-Solomon, Fehlerklassen"]
    end
    CLI --> Service
    CLI -. "serve" .-> Web
    Web --> Service
    Service --> Codec
    Service --> Video
    Service --> Domain
    Codec --> Domain
    Video --> Domain
    Video --> FFmpeg[("ffmpeg-Bibliotheken<br/>im PyAV-Wheel (H.264)")]
    CLI --> FS[("Dateisystem<br/>Eingabe, Ausgabe, .part")]
    Video --> FS
    Platform[("Videoplattform, z. B. YouTube<br/>manuell: Upload / Download")] -. "Neu-Kodierung, Skalierung" .-> FS
```

Es gibt keine Datenbank und keine Netzwerkzugriffe nach außen (das Container-Image enthält dasselbe Programm); die Weboberfläche lauscht standardmäßig nur auf `127.0.0.1`. Der Plattform-Upload ist ein manueller Schritt außerhalb von vidstore.

### Datenfluss
- **Encode:** Datei -> Chunks -> Frame-Nachricht (Header, CRC, Reed-Solomon) -> Pixelraster -> Frames -> H.264 -> `<out>.part` -> Selbstprüfung -> `<out>.mp4`
- **Decode:** mp4 -> Frames -> (ggf. Rückskalierung) -> Raster abtasten -> CRC/Reed-Solomon -> Chunks -> `<out>.part` -> sha256-Prüfung -> `<out>`

## Schichten und Verantwortung

| Schicht | Aufgabe | Darf nicht |
|---|---|---|
| `domain/` | Reine Fachlogik: Profile und Presets mit Validierung, Kapazitätsrechnung, Chunking, Frame- und Stream-Header, CRC, Reed-Solomon-Kapselung, Fehlerklassen | Dateien, Video, numpy-Bilder, CLI oder `av` kennen |
| `codec/` | Bytes <-> Pixelraster (numpy), einzelne Frames rendern und lesen, Strom zusammensetzen (`stream.py`) | `av` importieren, Dateien öffnen |
| `video/` | **Einziger Ort mit PyAV:** mp4 schreiben, Frames lesen, Trägerfilm als Frame-Quelle (später) | Fachregeln enthalten |
| `service/` | Anwendungsfälle für CLI und Web: Pfadprüfungen und Ausgabeschutz (`pipeline.py`), Port `Transcoder`, echte Umwandlung `VideoTranscoder` (`.part`, Selbstprüfung) | eine Oberfläche (`cli`, `web`) importieren |
| `cli/` | Typer-Befehle: Argumente, Meldungen, Exit-Codes; `serve` startet die Weboberfläche | Bildlogik enthalten |
| `web/` | FastAPI-App: temporärer Arbeitsordner (`workspace.py`), Aufträge nacheinander (`jobs.py`), Routen (`server.py`), Seite (`static/`, Schrift Courier Prime) | `cli` importieren |

Abhängigkeitsrichtung: `cli / web -> service -> codec / video -> domain`. Wird per **import-linter** bei jedem `just check` erzwungen (Meldung nennt Regel und Abhilfe).

### Zielstruktur
```
src/vidstore/
  domain/  profiles.py capacity.py chunking.py header.py fec.py errors.py
  codec/   grid.py frame_encoder.py frame_decoder.py stream.py
  video/   writer.py reader.py carrier.py
  service/ pipeline.py transcoder.py
  cli/     app.py
  web/     server.py workspace.py jobs.py static/ (index.html app.js style.css fonts/)
tests/     domain/ codec/ video/ service/ cli/ web/ scripts/
```

## Technologie-Stack

| Bereich | Wahl | Warum | Alternative |
|---|---|---|---|
| Sprache | Python 3.13 | numpy/PyAV-Ökosystem, schnelle Iteration | Rust/Go (mehr Aufwand, kleineres Ökosystem für Video) |
| Projekt-/Paketverwaltung | **uv** (`pyproject.toml`, `uv.lock`, `uv_build`) | schnell, reproduzierbar, eine Konfiguration, startet Befehle mit `uv run` | pip + venv, poetry |
| Task-Runner | **just** (`justfile`) | ein einheitlicher Einstieg, `just check` = der eine Prüfbefehl, gruppierte Beispiele | Makefile |
| CLI | **Typer** | Typ-Hinweise -> Befehle, Hilfe, Validierung, Fortschrittsbalken | argparse, Click |
| Pixelarbeit | **numpy** | vektorisiertes Bit-Packen, Raster rendern, Zellmitten abtasten, Skalieren | reine Python-Schleifen (zu langsam) |
| Video ein/aus | **PyAV** (`av`) mit gebündelten **ffmpeg**-Bibliotheken | kein externes ffmpeg nötig, Frames im Speicher streamen, Binary bleibt eigenständig | `ffmpeg` als Subprozess mit Pipes |
| Videocodec | **H.264** (`libx264`), CRF 18, `yuv420p`, konstante fps | von Plattformen akzeptiert, breit unterstützt | VP9/AV1 (langsamer, weniger Werkzeuge) |
| Fehlerkorrektur | **Reed-Solomon (GF(2⁸))** mit **reedsolo** (Public Domain), Blöcke ≤ 255 Byte, verschränkt | korrigiert Byte-Bursts, wie sie Videokompression erzeugt; ausgereifte Bibliothek; passt zur Byte-Schnittstelle | Hamming, BCH, LDPC, reine Wiederholung, Fountain-Codes, Eigenbau (siehe Entscheidungsprotokoll) |
| Header-Serialisierung | **msgspec** (msgpack, typisierte Structs) + stdlib `struct`/`zlib.crc32` | kompakt, schnell, validiert; fester Frame-Header ohne Abhängigkeit | JSON, pickle |
| Hash | stdlib `hashlib` (sha256) | reicht | – |
| Tests | **pytest**, **Hypothesis** (Property-Tests für Round-Trips), **pytest-cov** | Tests als Spezifikation, Randfälle automatisch finden | unittest |
| Kompressionssimulation im Test | **ffmpeg-CLI** (nur Test, wird übersprungen wenn nicht vorhanden) | unabhängig von PyAV, damit fairer Test der Robustheit | PyAV (nicht unabhängig) |
| Lint/Format | **ruff** | schnell, ein Werkzeug | flake8 + black |
| Typen | **mypy** (strict) | fängt Agentenfehler früh | pyright |
| Architekturregeln | **import-linter** | Schichtregeln als automatischer Check | Konvention allein (weich) |
| Weboberfläche | **FastAPI** (MIT) + **uvicorn** (BSD-3) + **python-multipart** (Apache-2.0); Tests mit **httpx** (BSD-3); Seite ohne Framework (HTML/CSS/JS) | Validierung eingebaut, gut testbar (`TestClient`), kein Build-Schritt | Starlette allein; Standardbibliothek (`cgi` fehlt in 3.13) |
| Schrift | **Courier Prime** (SIL OFL 1.1, TTF im Paket, mit Lizenzdatei) | Schreibmaschinen-Look, darf gebündelt werden | Special Elite (Apache-2.0) |
| Container | **Docker** (`Dockerfile`, zwei Stufen auf `python:3.13-slim`, Nutzer ohne Root, Health-Check), **Docker Compose** (`compose.yaml`, Port nur auf `127.0.0.1`) | ein Befehl zum Bauen/Starten ohne lokale Python-Umgebung | Binary (Story 9) |
| Image-Build in CI | **Kaniko** `v1.23.2` (archiviert), manueller Job, Ziel GitLab Container Registry, Tag kurzer Commit-Hash | baut ohne privilegierten Runner (lokal geprüft) | Buildah (scheitert ohne Privilegien), Docker-in-Docker (braucht privilegierten Runner) |
| Binary (spät) | **PyInstaller** | verbreitet für CLI-Binaries mit nativen Wheels | shiv, Nuitka |
| CI | **GitLab CI** (`.gitlab-ci.yml`): Docker-Runner (Tag `build`), Image `python:3.13-slim`, `uv` und `just` (PyPI `rust-just`) per pip, Stufen `lint` und `test` mit denselben `just`-Rezepten wie lokal, JUnit-Bericht, `UV_FROZEN=1`, Cache über `uv.lock` | Kursvorgabe/Empfehlung; keine Werkzeuge auf dem Runner-Host nötig | Shell-Runner (Tag `shell`: hängt von der Installation auf dem Host ab) |
| Sicherheit (Woche 8) | **pip-audit**, **pip-licenses**, **gitleaks** | Abhängigkeitsprüfung, Lizenzliste, Secret-Scan | – |

Regeln: eine passende Bibliothek je Aufgabe, nichts ohne Grund hinzufügen. Jede neue Abhängigkeit wird vor der Aufnahme geprüft (existiert, nötig, aktuell, Lizenz). Versionen werden beim Anlegen des Projekts gegen die aktuelle Dokumentation geprüft, nicht aus dem Gedächtnis des Agenten übernommen.

### Befehle (siehe `justfile`, gruppiert: Video, Trägerfilm, Vorführung, Entwicklung)
| Zweck | Befehl |
|---|---|
| Einrichten | `just setup` (`uv sync`) |
| **Ein Prüfbefehl** (lokal = CI) | `just check` = ruff (Lint + Format) + mypy (`src tests scripts`) + import-linter + pytest (schnelle Tests) |
| Alle Tests inkl. langsamer | `just test-all` |
| Bedienen | `just video`, `just decode`, `just transform`, … (rufen `uv run vidstore` auf) |
| Vorführung | `just showcase-all` (Beispieldaten aus `scripts/make_sample.py`, Ergebnisse in `sample/out/`) |
| Tests mit JUnit-Bericht (CI) | `just test-ci` |
| Binary bauen / testen | noch nicht vorhanden (Story 9) |

Langsame Tests (echtes Video, Kompression) tragen die pytest-Marke `slow`.

## Datenformat und Fehlerkorrektur (implementiert, `domain/`)

Reihenfolge beim Encode: **Datei → Chunks → Nachrichtenblock (Header + CRC32) → Reed-Solomon → Raster.** Decode umgekehrt. Jede Stufe ist ein eigenständiges, austauschbares Modul ohne Kenntnis der anderen:

| Modul | Aufgabe | Austauschbar über | Spec |
|---|---|---|---|
| `chunking.py` | Stream in gleich große Chunks zerlegen und prüfend zusammensetzen (lazy, konstanter Speicher) | Protokoll `Chunker` (`FixedSizeChunker`) | `docs/specs/01-chunking-und-framing.md` |
| `header.py` | Block fester Größe: `Sync 0xA5 · Typ · Index u32 · Länge u32 · CRC32 · Nutzdaten · 0x00-Auffüllung` (14 Byte Header, Big-Endian) | Funktionen `pack`/`unpack` (nur `Message`) | Spec 01 |
| `fec.py` | Reed-Solomon, `nsym` Paritätsbytes je Block (Standard 32 → korrigiert 16 Byte/Block), Blöcke gleichmäßig verteilt und byteweise **verschränkt**; ein Burst von `n·nsym/2` Byte wird korrigiert | Protokoll `ErrorCorrector` (`ReedSolomonCorrector`) | `docs/specs/02-fehlerkorrektur.md` |
| `records.py` | BOOT-Datensatz (feste 13 Byte: Version, Profil, Anzahl META-Bilder, Flag-Byte mit Trägerbit) und META-Datensatz (msgspec/msgpack: Name, Größe, sha256) mit Prüfung, `file_info` (sha256 blockweise) | – | `docs/specs/05-strom.md` |
| `errors.py` | `VidstoreError` mit `InvalidParameterError`, `ChunkSequenceError`, `FrameError`, `FecError`, `StreamError`, `VideoError` | – | – |

**Mehrstufiger Schutz gegen falsche Daten:** Reed-Solomon repariert oder scheitert laut (`FecError`); in seltenen Fällen kann es über dem Limit fehlkorrigieren, das fängt die CRC32 der Nachricht ab; ein leeres/weißes Bild fängt das Sync-Byte ab; am Ende prüft die Pipeline sha256 der ganzen Datei. Test `test_heavy_random_damage_never_yields_a_wrong_message` sichert die Kette ab.

**Größenableitung:** Der Codec liefert die Bytes je Bild `frame_bytes`; der Aufrufer rechnet `message_capacity = max_data_size(frame_bytes)` (Fehlerkorrektur), `chunk_size = payload_capacity(message_capacity)` (Header) und füllt Restbytes im Bild mit 0x00.

## Raster (implementiert, `codec/grid.py`)

- `render(data, profile)` zeichnet einen Byte-Block als Zellraster in ein RGB-Bild (`numpy`, `uint8`), `read(image, profile)` liest ihn zurück (immer `frame_bytes` Bytes; die echte Länge steht im Nachrichtenheader).
- Rand: Ring aus einer Zelle als Schachbrett, Ecke oben links schwarz; Restpixel weiß. Bit 1 = dunkel; 2 Bit = Graustufen 255/170/85/0; 3 Bit = ein Bit je Farbkanal.
- Lesen: Mittelwert des inneren Quadrats jeder Zelle (äußere `cell // 4` Pixel ignoriert), dann Schwelle 128 bzw. nächste Graustufe.
- Rastergröße kommt aus `domain/capacity.grid_shape`, damit Kapazitätsrechnung und Raster nie auseinanderlaufen.
- Bekannte Grenze: 2 Bit (feste Graustufen) verträgt keinen Kontrastverlust; für Plattformen 1 Bit (`youtube`).

## Strom (implementiert, `codec/stream.py`)

- Aufbau `BOOT × 4 | META × m | DATA × d`, jedes Bild `repeat`-mal. Jedes Bild = `grid.render(fec.encode(header.pack(...)))`.
- BOOT-Bilder in festem Layout (1 Bit, Zelle 16, nsym 32, Auflösung aus der Bildgröße), damit der Decoder ohne Vorwissen startet; Suche höchstens in den ersten 300 Bildern.
- `encode_frames(source, info, profile)` prüft alles vorab und liest dann Chunk für Chunk (konstanter Speicher). `decode_frames(images, sink)` schreibt fortlaufend und gibt erst nach vollständigen Daten + sha256 den `FileInfo` zurück, sonst `StreamError`; aufräumen (`.part`) macht der Aufrufer.
- Beschädigte Kopien werden übersprungen (Wiederholung heilt); fehlende Indizes werden benannt; gleicher Index mit anderem Inhalt, falsche Reihenfolge, mehr Daten als angekündigt, BOOT mitten im Strom → `StreamError`. Gespeicherter Dateiname wird vor dem Schreiben geprüft (kein Pfadanteil, ≤ 255 Byte).

## Video und Umwandlung (implementiert, `video/`, `cli/transcoder.py`)

- `video/writer.py` `write_video(frames, path, fps)`: H.264 (`libx264`), CRF 18, x264-Voreinstellung `medium`, `yuv420p`, Container immer mp4. `video/reader.py` `read_video(path)`: Bilder als RGB, eins nach dem anderen. Der Adapter kennt nur Bilder (import-linter: `video` importiert weder `codec` noch `cli`).
- `VideoTranscoder` setzt den Port `Transcoder` um: Encode = `file_info` → Strom → `<ziel>.part` → Selbstprüfung (Decode + sha256) → `os.replace`; Decode = Teildatei im Zielordner → Prüfung → `os.replace`; ohne OUTPUT gespeicherter Name im aktuellen Ordner, nie überschreiben. Bei jedem Fehler wird die Teildatei gelöscht, ein altes Ziel bleibt.
- Writer/Reader werden hineingereicht: Fehlerfälle (Schreibfehler, verfälschtes Video) sind ohne echtes Video testbar.
- Messung (MacBook, 10 Kerne, ein Prozess): 1 MB mit `bw-hd` ≈ 17,5 s Encode inkl. Selbstprüfung, ≈ 7,6 s Decode. Aufteilung (2026-12-06): Encode ohne Selbstprüfung 9,8 s = Reed-Solomon 27 %, Zeichnen (numpy) 25 %, x264 und Schreiben 48 %; Decode = PyAV 5 %, Zellen lesen (numpy) 41 %, Reed-Solomon 54 %. Ein Versuch mit parallelen Prozessen (nicht übernommen) brachte Encode 1,5×, Decode 2,4×, Standard-`encode` 1,7× bei identischem Ergebnis, siehe Story 11 und `project-course/entries/023-paralleles-rendern.md`.

## Trägerfilm (implementiert, `codec/carrier.py`, `video/carrier.py`)

- Zwei waagerecht benachbarte Innenzellen tragen ein Symbol: je Kanal `Mitte` = Paarmittel des Films (begrenzt auf `[s, 255 − s]`), links `Mitte ± s`, rechts `Mitte ∓ s`. Lesen: `links − rechts > 0`, ohne Film. 1 Bit (alle Kanäle) oder 3 Bit (je Kanal); Grau verboten. Kapazität: `(cols // 2) · rows` Symbole (`capacity.symbol_count`).
- `video/carrier.py` liefert den Film endlos: Cover-Skalierung + mittiger Zuschnitt, Abbildung nach Zeitstempel (exakt mit `Fraction`), Schleife. Jede `repeat`-Kopie liegt auf dem nächsten Filmbild; BOOT bleibt reines S/W.
- BOOT: Flag-Byte Bit 0 = Träger; die Stärke wird nicht gespeichert (beim Lesen unnötig).

## Rückskalierung (implementiert, `codec/rescale.py`)

- BOOT-Suche: jedes Bild in eigener Größe; die ersten 3 Bilder zusätzlich in Standardgrößen gleichen Seitenverhältnisses (16:9 von 360p bis 4K, vier 4:3-Größen), kleinste zuerst. Angenommen nur, wenn die im BOOT gespeicherte Größe dem Kandidaten entspricht.
- Danach wird jedes Bild (gleiche ausgelieferte Größe Pflicht) bilinear auf die gespeicherte Größe zurückskaliert; eigene numpy-Skalierung mit Pixelmitten-Ausrichtung, kein OpenCV.
- Gemessen: `youtube`-mp4, auf 720p bzw. 480p bei CRF 28 neu kodiert, decodiert bitgenau (`slow`). Grenze: Originale außerhalb der Liste (z. B. 480×320) werden verkleinert nicht gefunden.

## Weboberfläche (implementiert, `web/`)

- `vidstore serve [--host 127.0.0.1] [--port 3000] [--max-upload-mb 1024] [--max-workspace-mb 2048] [--max-disk-mb 8192]`, `just serve [--port N]`.
- Arbeitsordner: `tempfile.TemporaryDirectory`, beim Beenden (auch Strg+C, auch bei Absturz des Servers) gelöscht; Dateien unter zufälliger ID, Name nur als Datum; Grenzen je Upload, für alle Uploads und für **alle Dateien zusammen** (Uploads + Ergebnisse + Teildateien, `--max-disk-mb`); der Datenträger muss mindestens 256 MB frei behalten. Laufende Aufträge werden etwa alle 0,25 s und vor dem Anlegen des Ergebnisses geprüft und enden bei Überschreitung mit Meldung; Uploads ohne `Content-Length` werden abgelehnt (411), zu große schon vor dem Lesen des Inhalts (413).
- Aufträge (`encode`, `decode`, `verify`) laufen in einem Arbeits-Thread nacheinander; Fehler beenden nur den Auftrag. Die Seite fragt den Status jede Sekunde ab.
- Fortschritt: `service` meldet `(Phase, erledigt, gesamt)` über eine optionale Rückruffunktion (Encode: Bilderzahl exakt vorab über `stream.frame_count`, mit Selbstprüfung beide Durchläufe gegen eine Summe; Decode: Summe nach den META-Bildern). Restzeit linear hochgerechnet; gemessen: nach 2,4 s Vorhersage 15,9 s, tatsächlich 17,0 s (1 MB, `bw-hd`).
- Fehler immer `{"error": …}` (400/404/413, 500 ohne Details). Seite setzt Nutzerdaten nur als Text ein. API-Doku (`/docs`) ist abgeschaltet.

## CLI (implementiert, `cli/`)

- `app.py`: Typer-Befehle `encode`, `decode`, `verify`, `info`, `presets`, `--version`; jede Hilfe mit Wertebereichen und Beispiel. Erwartete Fehler (`VidstoreError`) werden zentral in `Error: …` auf stderr und Exit 1 übersetzt; Bedienfehler der CLI-Bibliothek Exit 2.
- `pipeline.py`: Prüfungen vor jeder Arbeit (Eingabe vorhanden, Ausgabe `.mp4`, Ausgabe ≠ Eingabe/Video auch mit `--force`, auch über Symlink oder `..`; vorhandene Ausgabe nur mit `--force`) und der Port **`Transcoder`** (`encode`, `decode`, `verify`). Bis Codec und Video existieren, ist der Standard `UnavailableTranscoder` und meldet ehrlich "not implemented yet"; Tests nutzen einen Fake über `typer.Context.obj`.
- Domain-Teile dafür: `profiles.py` (Profil, Presets, Grenzen, `parse_resolution`) und `capacity.py` (Nutzbytes je Bild: Raster mit einer Zelle Rand → Reed-Solomon → Header; Plan für Frames und Dauer).

## Querschnitt

- **Fehlerbehandlung:** erwartbare Fehler sind eigene Klassen (`VidstoreError` + Unterklassen) in `domain/errors.py`; nur `cli` übersetzt sie in Meldung + Exit 1, kein Stacktrace. Kein leeres `except`.
- **Korrektheit vor Geschwindigkeit:** lieber lauter Fehler als falsche Datei. Encode prüft sich selbst (Decode + sha256), Decode prüft vor dem Umbenennen.
- **Datensicherheit:** Schreiben nach `<out>.part`, danach atomar `os.replace`. Ausgabe darf nie Eingabe, Träger oder zu dekodierendes Video sein, auch nicht mit `--force`.
- **Speicher:** Streaming, konstanter Speicherbedarf unabhängig von der Dateigröße.
- **Sicherheit:** keine Shell-Aufrufe mit Nutzereingaben, Eingaben validieren (Pfad, Wertebereiche), keine Secrets im Repo, keine ausführlichen Fehlermeldungen/Stacktraces für Nutzer. **Messbefunde und offene Punkte (u. a. Decoder-Speicher bei manipulierten Videos): [`docs/sicherheit.md`](sicherheit.md).**
- **Testbarkeit:** `domain` rein, damit ohne ffmpeg testbar; Round-Trips im Speicher (Hypothesis), echte mp4-Round-Trips und simulierte Plattformkompression als `slow`.

## Offene Punkte
- **Persistente Daten** (Kurskriterium 1): die Architektur hat bislang keine Datenhaltung. Entscheidung offen (Dozent abstimmen / Persistenzteil ergänzen, siehe `docs/projekt-briefing.md` §9). Falls ein Persistenzteil kommt, entsteht eine eigene Schicht `repository/` (SQLite, parametrisierte Abfragen) mit ADR.
- **Fehlerkorrektur-Parameter:** Standardwerte `nsym` 32 / `youtube` 64 sind Vorschlag, endgültig bei der Preset-Story; Messung mit echter Plattformkompression steht aus (Story 6). Löschdecodierung (Erasures) und Korrektur über mehrere Frames (gedroppte Frames) sind bewusst später.
- **Lizenz:** PyAV bündelt ffmpeg/x264 (GPL-Anteile möglich); vor Weitergabe eines Binaries klären.
- Konkrete Versionen der Pakete beim Anlegen von `pyproject.toml` prüfen.

## Entscheidungsprotokoll
Eine Zeile pro wichtiger Entscheidung. Abgelehnte Agent-Vorschläge gehören ausdrücklich hinein.

| Datum | Entscheidung | Begründung | Alternative (z. B. Agent-Vorschlag) |
|---|---|---|---|
| 2026-11-13 | Vier Schichten `domain` / `codec` / `video` / `cli`, Regeln per import-linter | Fachlogik rein und testbar; `av` nur an einer Stelle; Regeln automatisch statt nur in Anweisungen | flache Modulstruktur |
| 2026-11-13 | uv als Projekt- und Paketverwaltung, just als Task-Runner | reproduzierbar, ein Prüfbefehl lokal wie in CI | pip + venv, Makefile |
| 2026-11-13 | PyAV mit gebündeltem ffmpeg statt ffmpeg-Subprozess; ffmpeg-CLI nur im Test | Streaming im Speicher, kein externes Programm nötig, eigenständiges Binary; Test mit unabhängigem Werkzeug | `ffmpeg` über Pipes |
| 2026-11-13 | Typer, numpy, reedsolo, msgspec je eine Bibliothek pro Aufgabe | weniger Eigencode, ausgereift | argparse; eigene Reed-Solomon-Implementierung |
| 2026-11-13 | Prüfsumme (sha256 + Größe) im Stream-Header, nicht am Ende | `info` kann sie anzeigen, Decode kennt das Soll vorher; Kosten: Eingabe wird zweimal gelesen | Trailer-Frame am Ende (Einzeldurchlauf) |
| 2026-11-13 | Selbstvalidierung beim Encode, `.part` + atomares Umbenennen | nie ein kaputtes Video oder eine halbe Ausgabe | Validierung nur im separaten `verify` |
| 2026-11-13 | Sync-Byte im Frame-Header | ein leeres Bild wäre sonst per Reed-Solomon/CRC ein gültiger Frame | CRC allein |
| 2026-11-13 | Ausgabeschutz auch mit `--force` | vertauschte Argumente haben im ersten Anlauf Daten zerstört | `--force` nur gegen vorhandene Ausgabe prüfen |
| 2026-11-13 | OpenCV nur falls PyAV-Skalierung + numpy nicht reichen | schwere Abhängigkeit | OpenCV von Anfang an |
| 2026-11-13 | Fehlerkorrektur: Reed-Solomon über GF(2⁸) mit `reedsolo`, `nsym` je Block einstellbar (2–254) | Videokompression erzeugt Byte-Bursts, RS korrigiert genau das; geprüft: `nsym=32` korrigiert 16 Byte, 17 scheitern laut; Public Domain | Hamming (nur 1 Bit je Block), BCH (kaum Python-Bibliotheken), LDPC/Turbo (stark, aber kein kleines geprüftes Paket, schwer zu testen), reine Wiederholung (gibt es schon als `repeat`, korrigiert nicht im Bild), Fountain-Codes über Frames (später), Eigenbau der RS-Mathematik |
| 2026-11-13 | Verschränkung (Interleaving) und gleichmäßig verteilte Blockgrößen | Ein zusammenhängender Schaden (Kompressionsblock) trifft viele Blöcke wenig statt einen ganz; Test mit Burst über `n·nsym/2` Byte | Blöcke hintereinander (ein Burst zerstört einen Block) |
| 2026-11-13 | Reihenfolge Chunk → Nachricht (CRC) → Reed-Solomon → Raster; CRC nur über Nutzdaten | RS schützt auch den Header; CRC fängt seltene Fehlkorrekturen, Sync-Byte leere Bilder | CRC über Header + Nutzdaten (robuster, später prüfbar); RS vor dem Header |
| 2026-11-13 | Chunking, Nachricht und Fehlerkorrektur als drei unabhängige Module hinter Protokollen (`Chunker`, `ErrorCorrector`) | austauschbar und einzeln testbar; kein Modul kennt ein anderes | ein gemeinsamer Codec-Block |
| 2026-11-13 | Fester 14-Byte-Header, Big-Endian, Index u32 | einfach, ausreichend (4 Mrd. Frames), keine Zusatzbibliothek | msgspec für jeden Frame (zu groß/langsam) |
| 2026-11-13 | CI auf dem Docker-Runner (Tag `build`) mit Image `python:3.13-slim` statt Shell-Runner; `just` über PyPI-Paket `rust-just` | Docker-Runner ist aktiv und braucht keine Vorinstallation; Shell-Runner `#79` hängt von der Host-Installation ab, `#78` ist pausiert; kein Download von GitHub nötig | Shell-Runner; uv-Image von ghcr.io (Zugriff ungewiss) |
| 2026-11-13 | CLI hängt über das Protokoll `Transcoder` an der Umwandlung; bis zur echten Pipeline meldet `UnavailableTranscoder` "not implemented yet" | CLI, Hilfe und Prüfungen sind jetzt fertig und testbar; nichts wird vorgetäuscht | CLI erst nach Codec/Video bauen; Platzhalter, der eine leere Datei schreibt (verworfen: täuscht Funktion vor) |
| 2026-11-13 | Profil-Grenzen: Farbbits 1–3, Zelle 4–64, Breite 64–7680, Höhe 64–4320 (gerade), fps 1–60, Wiederholung 1–10, FEC 2–254; Presets `bw-hd` (Standard), `bw-4k`, `color-hd`, `youtube` | gerade Maße wegen yuv420p; Grenzen als Vorschlag, Presets endgültig nach Messung (Story 6) | Prüfung der Grenzen in Typer (`min`/`max`): würde Exit 2 und eine allgemeine Meldung liefern statt der Domain-Meldung |
| 2026-11-13 | Platzhalter `hello` (+ `domain/greeting.py` und Tests) entfernt | war nur für das Walking Skeleton gedacht, durch echte Befehle ersetzt | behalten (toter Code) |
| 2026-11-13 | Raster liest den Mittelwert des inneren Quadrats jeder Zelle (Rand `cell // 4` ignoriert) | Kompressionsartefakte sitzen an Zellkanten; Test mit komplett zerstörten Kanten | ein Pixel in der Zellmitte (empfindlich gegen Rauschen); ganze Zelle mitteln (Kanten verfälschen das Ergebnis, durch Mutationsprobe als ungetestet aufgefallen) |
| 2026-11-13 | Feste Graustufen 255/170/85/0 für 2 Bit, Grenze bei Kontrastverlust dokumentiert statt verdeckt | einfach, für Plattformen gibt es 1 Bit; Kalibrierung über den Rand ist möglich, aber erst bei Bedarf | Stufen aus dem Rand kalibrieren (später) |
| 2026-11-13 | BOOT-Datensatz als feste 13-Byte-Struktur mit Formatversion, BOOT-Bilder fest 1 Bit / Zelle 16 / nsym 32, 4 Kopien | ohne Vorwissen und ohne Bibliothek lesbar; Version erlaubt spätere Formatänderung mit klarer Meldung (Agent-Vorschlag, Carlo gab Go ohne Änderung) | BOOT ebenfalls per msgspec; Zelle 32 |
| 2026-11-13 | META per msgspec/msgpack, Dateiname wird bei Encode und Decode geprüft | kompakt, typgeprüftes Entpacken; Name aus dem Video ist fremde Eingabe (Pfadangriff) | JSON |
| 2026-11-13 | Decoder vergleicht Duplikate nur mit dem vorigen Bild (Strom ist geordnet) und schreibt fortlaufend, Prüfung am Ende | konstanter Speicher; falsche Reihenfolge wird laut gemeldet | Menge aller Indizes (verträgt Umordnung); alles im Speicher sammeln |
| 2026-11-13 | Video-Adapter als zwei Funktionen (`write_video`, `read_video`), in `VideoTranscoder` hineingereicht; `video` kennt keine Raster/Ströme (import-linter) | austauschbar und ohne echtes Video testbar; Adapter bleibt dünn | Klassen mit Protokoll; feste Kopplung |
| 2026-11-13 | Teildatei beim Decode im Zielordner, ohne OUTPUT nie überschreiben | `os.replace` ist nur im selben Dateisystem atomar (Test, durch Mutationsprobe ergänzt); `force` fehlt im Port | Teildatei im Temp-Ordner; `force` an den Port durchreichen |
| 2026-11-13 | Platzhalter `UnavailableTranscoder` und `NotImplementedYetError` entfernt, CLI nutzt `VideoTranscoder` | Spec-03-Verhalten "not implemented yet" durch Spec 06 abgelöst; der zugehörige Test wurde wegen der Spec-Änderung ersetzt | Platzhalter behalten (toter Code) |
| 2026-11-13 | Trägerfilm auf unserem bestehenden Format statt Marcos vollständiger Formatbeschreibung (`VST1`, Typ 0/1/2, gleich große FEC-Blöcke, `veryfast`) | Teamentscheidung (Marco) auf Rückfrage des Agenten: Specs 01–05 bleiben stabil, Schritt bleibt prüfbar; Abweichungen in Spec 07 aufgelistet | Format komplett an die Beschreibung anpassen |
| 2026-11-13 | Auflösungssuche/Rückskalierung nicht zusammen mit dem Trägerfilm | Teamentscheidung (Marco): eigener kleiner Schritt (Story 8) | beides in einem Schritt |
| 2026-11-13 | Trägerflag im bisher reservierten BOOT-Byte, Stärke nicht gespeichert, Schachbrett-Rand bleibt | Format bleibt 13 Byte / Version 1; Decoder braucht die Stärke nicht; Rand für spätere Ausrichtung | Feld + Version 2; Stärke wie in der Beschreibung speichern; Film bis zum Rand |
| 2026-11-13 | Rückskalierung mit eigener bilinearer numpy-Skalierung im `codec`; Kandidaten kleinste zuerst; Suche nur in den ersten 3 Bildern | kein neues Paket, Codec braucht kein Video; 4K zuerst kostete im Test das Vierfache; begrenzte Suche verhindert minutenlanges Skalieren fremder Videos (Lehre Anlauf 1) | PyAV/swscale im Decoder; OpenCV |
| 2026-11-13 | Weboberfläche mit FastAPI, temporärem Arbeitsordner, Aufträgen nacheinander; Grenze 1 GB je Datei (Marco, statt vorgeschlagener 500 MB), 2 GB alle Uploads | Plan des Agenten, von Marco freigegeben; Aufträge im Hintergrund, weil Umwandeln Minuten dauern kann | Starlette; Standardbibliothek; Prozess-Pool |
| 2026-11-13 | Gemeinsamer Anwendungsteil `service/` (vorher in `cli/`), import-linter: `web` importiert nicht `cli`, `service` keine Oberfläche | Web nutzt dieselben Prüfungen und dieselbe Umwandlung; CLI darf `serve` starten | Web importiert aus `cli/` |
| 2026-11-13 | `httpx2` (von Starlette 1.x für den TestClient empfohlen) nicht installiert, bei `httpx` geblieben | Herkunft des Pakets ungeprüft, Name typosquatting-verdächtig; `httpx` funktioniert (nur Warnung) | sofort `httpx2` installieren |
| 2026-11-13 | Container-Image + Compose; manueller CI-Job `build-image` lädt `$CI_REGISTRY_IMAGE:<kurzer Hash>` hoch (Carlo: GitLab Registry, kurzer Hash) | Bereitstellung ohne lokale Python-Umgebung; Hochladen nur bewusst per Knopfdruck | JFrog Artifactory; voller Hash; Build bei jedem Push |
| 2026-11-13 | Kaniko statt Buildah für den CI-Build, trotz archiviertem Projekt | Buildah scheiterte lokal ohne Privilegien (`unshare(CLONE_NEWUSER)`), Chainguard-Kaniko ist nicht öffentlich; Risiko: keine Sicherheitsupdates mehr → später ersetzen, wenn ein privilegierter oder rootless-fähiger Runner verfügbar ist | Docker-in-Docker; Buildah |
| 2026-12-06 | Paralleles Rendern/Lesen mit Prozess-Pool **getestet, nicht übernommen** | Gemessen: Encode 1,5×, Decode 2,4×, Standard-`encode` 1,7×, Ausgabe byte-identisch; Kosten: Komplexität (Pool bei Abbruch/Plattengrenze beenden), Speicher, alle Kerne belegt; Entscheidung beim Team | Kompiliertes Reed-Solomon, PyAV-Hochskalierung (ungetestet) |
| offen | Persistente Daten / Datenbank | Kurskriterium; Team und Dozent müssen entscheiden | Agent-Vorschlag aus Anlauf 1 (SQLite für Presets/Job-Historie) wurde dort vom Team verworfen; hier neu zu bewerten |

> Hinweis: Die Zeilen oben übernehmen bewährte Entscheidungen aus dem ersten Anlauf als **Vorschlag**; sie gelten erst, wenn das Team sie bestätigt (Ablehnung/Anpassung hier eintragen, auch das gehört ins Tagebuch).
