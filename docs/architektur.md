# Architektur – vidstore

**Stand:** 2026-11-13 · **Status:** Entwurf, von Carlo Derouaux mit Agent (Claude) erstellt; vom Team zu bestätigen. Hintergrund und Abläufe: `docs/projekt-briefing.md`.

vidstore ist ein Kommandozeilenwerkzeug: Eine Datei wird als mp4-Video aus Pixelrastern gespeichert und bitgenau wieder hergestellt, auch nach verlustbehafteter Neu-Kodierung. Es gibt keinen Zustand zwischen Läufen: Eingabe ist ein Dateipfad, Ausgabe ein Dateipfad.

## Skizze

```mermaid
flowchart TD
    User([Nutzer / Terminal]) --> CLI
    subgraph vidstore
      CLI["cli<br/>Typer-Befehle, pipeline.py (Anwendungsfälle, Prüfungen, Meldungen)"]
      Codec["codec<br/>Bytes <-> Pixelraster (numpy), stream.py"]
      Video["video<br/>PyAV-Adapter: writer, reader, carrier"]
      Domain["domain<br/>Profile, Kapazität, Chunking, Header, CRC, Reed-Solomon, Fehlerklassen"]
    end
    CLI --> Codec
    CLI --> Video
    CLI --> Domain
    Codec --> Domain
    Video --> Domain
    Video --> FFmpeg[("ffmpeg-Bibliotheken<br/>im PyAV-Wheel (H.264)")]
    CLI --> FS[("Dateisystem<br/>Eingabe, Ausgabe, .part")]
    Video --> FS
    Platform[("Videoplattform, z. B. YouTube<br/>manuell: Upload / Download")] -. "Neu-Kodierung, Skalierung" .-> FS
```

Es gibt keine Datenbank und keine Netzwerkzugriffe im Programm. Der Plattform-Upload ist ein manueller Schritt außerhalb von vidstore.

### Datenfluss
- **Encode:** Datei -> Chunks -> Frame-Nachricht (Header, CRC, Reed-Solomon) -> Pixelraster -> Frames -> H.264 -> `<out>.part` -> Selbstprüfung -> `<out>.mp4`
- **Decode:** mp4 -> Frames -> (ggf. Rückskalierung) -> Raster abtasten -> CRC/Reed-Solomon -> Chunks -> `<out>.part` -> sha256-Prüfung -> `<out>`

## Schichten und Verantwortung

| Schicht | Aufgabe | Darf nicht |
|---|---|---|
| `domain/` | Reine Fachlogik: Profile und Presets mit Validierung, Kapazitätsrechnung, Chunking, Frame- und Stream-Header, CRC, Reed-Solomon-Kapselung, Fehlerklassen | Dateien, Video, numpy-Bilder, CLI oder `av` kennen |
| `codec/` | Bytes <-> Pixelraster (numpy), einzelne Frames rendern und lesen, Strom zusammensetzen (`stream.py`) | `av` importieren, Dateien öffnen |
| `video/` | **Einziger Ort mit PyAV:** mp4 schreiben, Frames lesen, Trägerfilm als Frame-Quelle (später) | Fachregeln enthalten |
| `cli/` | Typer-Befehle, Anwendungsfälle (`pipeline.py`): Argumente prüfen, Ausgabeschutz, `.part`-Handling, Fehler in Meldung + Exit-Code 1 übersetzen | Bildlogik enthalten |

Abhängigkeitsrichtung: `cli -> codec / video -> domain`. Wird per **import-linter** bei jedem `just check` erzwungen (Meldung nennt Regel und Abhilfe).

### Zielstruktur
```
src/vidstore/
  domain/  profiles.py capacity.py chunking.py header.py fec.py errors.py
  codec/   grid.py frame_encoder.py frame_decoder.py stream.py
  video/   writer.py reader.py carrier.py
  cli/     app.py pipeline.py
tests/     domain/ codec/ video/ cli/        (spiegelt src)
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
| Fehlerkorrektur | **reedsolo** | ausgereifte Reed-Solomon-Implementierung | Eigenbau |
| Header-Serialisierung | **msgspec** (msgpack, typisierte Structs) + stdlib `struct`/`zlib.crc32` | kompakt, schnell, validiert; fester Frame-Header ohne Abhängigkeit | JSON, pickle |
| Hash | stdlib `hashlib` (sha256) | reicht | – |
| Tests | **pytest**, **Hypothesis** (Property-Tests für Round-Trips), **pytest-cov** | Tests als Spezifikation, Randfälle automatisch finden | unittest |
| Kompressionssimulation im Test | **ffmpeg-CLI** (nur Test, wird übersprungen wenn nicht vorhanden) | unabhängig von PyAV, damit fairer Test der Robustheit | PyAV (nicht unabhängig) |
| Lint/Format | **ruff** | schnell, ein Werkzeug | flake8 + black |
| Typen | **mypy** (strict) | fängt Agentenfehler früh | pyright |
| Architekturregeln | **import-linter** | Schichtregeln als automatischer Check | Konvention allein (weich) |
| Binary (spät) | **PyInstaller** | verbreitet für CLI-Binaries mit nativen Wheels | shiv, Nuitka |
| CI | **GitLab CI** (`.gitlab-ci.yml`: Stufen `lint`, `test`, derselbe Befehl wie lokal) | Kursvorgabe/Empfehlung | – |
| Sicherheit (Woche 8) | **pip-audit**, **pip-licenses**, **gitleaks** | Abhängigkeitsprüfung, Lizenzliste, Secret-Scan | – |

Regeln: eine passende Bibliothek je Aufgabe, nichts ohne Grund hinzufügen. Jede neue Abhängigkeit wird vor der Aufnahme geprüft (existiert, nötig, aktuell, Lizenz). Versionen werden beim Anlegen des Projekts gegen die aktuelle Dokumentation geprüft, nicht aus dem Gedächtnis des Agenten übernommen.

### Befehle (im Walking Skeleton angelegt, siehe `justfile`)
| Zweck | Befehl |
|---|---|
| Einrichten | `just setup` (`uv sync`) |
| **Ein Prüfbefehl** (lokal = CI) | `just check` = ruff (Lint + Format) + mypy + import-linter + pytest (schnelle Tests) |
| Alle Tests inkl. langsamer | `just test-all` |
| Starten | `uv run vidstore <befehl>` |
| Binary bauen / testen | `just build` / `just test-binary` |

Langsame Tests (echtes Video, Kompression) tragen die pytest-Marke `slow`.

## Querschnitt

- **Fehlerbehandlung:** erwartbare Fehler sind eigene Klassen (`VidstoreError` + Unterklassen) in `domain/errors.py`; nur `cli` übersetzt sie in Meldung + Exit 1, kein Stacktrace. Kein leeres `except`.
- **Korrektheit vor Geschwindigkeit:** lieber lauter Fehler als falsche Datei. Encode prüft sich selbst (Decode + sha256), Decode prüft vor dem Umbenennen.
- **Datensicherheit:** Schreiben nach `<out>.part`, danach atomar `os.replace`. Ausgabe darf nie Eingabe, Träger oder zu dekodierendes Video sein, auch nicht mit `--force`.
- **Speicher:** Streaming, konstanter Speicherbedarf unabhängig von der Dateigröße.
- **Sicherheit:** keine Shell-Aufrufe mit Nutzereingaben, Eingaben validieren (Pfad, Wertebereiche), keine Secrets im Repo, keine ausführlichen Fehlermeldungen/Stacktraces für Nutzer.
- **Testbarkeit:** `domain` rein, damit ohne ffmpeg testbar; Round-Trips im Speicher (Hypothesis), echte mp4-Round-Trips und simulierte Plattformkompression als `slow`.

## Offene Punkte
- **Persistente Daten** (Kurskriterium 1): die Architektur hat bislang keine Datenhaltung. Entscheidung offen (Dozent abstimmen / Persistenzteil ergänzen, siehe `docs/projekt-briefing.md` §9). Falls ein Persistenzteil kommt, entsteht eine eigene Schicht `repository/` (SQLite, parametrisierte Abfragen) mit ADR.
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
| offen | Persistente Daten / Datenbank | Kurskriterium; Team und Dozent müssen entscheiden | Agent-Vorschlag aus Anlauf 1 (SQLite für Presets/Job-Historie) wurde dort vom Team verworfen; hier neu zu bewerten |

> Hinweis: Die Zeilen oben übernehmen bewährte Entscheidungen aus dem ersten Anlauf als **Vorschlag**; sie gelten erst, wenn das Team sie bestätigt (Ablehnung/Anpassung hier eintragen, auch das gehört ins Tagebuch).
