# Spec 03 – CLI für die normale Umwandlung (Befehle, Optionen, Hilfe)

**Status: ENTWURF, nicht freigegeben; umgesetzt** (`cli/app.py`, `cli/pipeline.py`, `domain/profiles.py`, `domain/capacity.py`; Tests in `tests/cli/test_cli.py`, `tests/domain/test_profiles.py`, `tests/domain/test_capacity.py`). Vom Agenten (Claude) für Carlo Derouaux entworfen; Detailentscheidungen vom Agenten getroffen, Team bestätigt noch. Ohne Freigabe (Namen + Datum) bleibt sie Entwurf; Code und Tests entstehen auf Wunsch des Teams trotzdem zuerst.

## Bezug
Backlog: Story 5 (Presets/Optionen), Teil von Story 4 und 7 · Kernfunktion: Datei ↔ Video umwandeln · Komponenten: `cli` (`app.py`, `pipeline.py`), `domain` (`profiles.py`, `capacity.py`, `errors.py`). **Nicht** im Scope: Trägerfilm (`--carrier`, `--strength`), Raster/Video-Umwandlung selbst (Story 3, 4, 6).

## Story
Als Nutzer möchte ich `vidstore` mit klaren Befehlen und einer verständlichen Hilfe bedienen, Presets und Optionen wählen und vorab sehen, wie groß das Video wird, damit ich Datenrate gegen Robustheit abwägen kann und bei falscher Bedienung eine kurze Meldung statt eines Stacktrace bekomme.

## Befehle
```
vidstore encode INPUT OUTPUT.mp4 [--preset NAME] [--color 1|2|3] [--cell-size N] [--resolution WxH]
                                 [--fps N] [--repeat N] [--fec N] [--force] [--no-verify]
vidstore decode VIDEO [OUTPUT] [--force]
vidstore verify FILE VIDEO
vidstore info FILE [--preset … und die Profil-Optionen von encode]
vidstore presets
vidstore --version | --help          (jeder Befehl hat --help mit Beschreibung, Optionen, Wertebereichen, Beispiel)
```
Hinweis zur Hilfe: Typer zeigt Pflichtargumente als `{INPUT}`, optionale als `[OUTPUT]`.
```
```
- Ein Profil = Preset + Überschreibungen. Jede Option überschreibt den Wert des Presets. Standard-Preset `bw-hd`.
- **Presets (Vorschlag):** `bw-hd` 1920x1080, 1 Bit, Zelle 8, 30 fps, Wiederholung 1, FEC 32 · `bw-4k` 3840x2160, sonst wie `bw-hd` · `color-hd` 1920x1080, 3 Bit, Zelle 8, 30 fps, Wiederholung 1, FEC 32 · `youtube` 1920x1080, 1 Bit, Zelle 16, 30 fps, Wiederholung 2, FEC 64.
- **Wertebereiche:** Farbbits 1–3 (1 S/W, 2 vier Graustufen, 3 acht Farben) · Zellgröße 4–64 · Breite 64–7680 und Höhe 64–4320, beide gerade · fps 1–60 · Wiederholung 1–10 · FEC (`nsym`) 2–254.
- **Kapazität (rein berechnet):** Zellraster = `(Breite // Zelle − 2) × (Höhe // Zelle − 2)` (1 Zelle Rand ringsum); Bytes/Bild = `Zellen · Bits // 8`; Nachrichtenkapazität = `max_data_size(Bytes/Bild)` (Spec 02); Nutzbytes/Bild = Nachrichtenkapazität − 14 (Spec 01). Mindestens 1 Nutzbyte nötig.
- **Plan (Schätzung):** 4 BOOT-Frames, META-Frames (angenommen 300 Byte Metadaten), DATA-Frames = `ceil(Dateigröße / Nutzbytes)`; Videoframes = Summe · Wiederholung; Dauer = Videoframes / fps.
- **Ausgabe-Konventionen:** Fehler nach stderr als `Error: <Meldung>`, Exit-Code 1; falsche Bedienung (unbekannte Option, ungültiger Typ) Exit-Code 2 durch die CLI-Bibliothek; Erfolg 0. Nie ein Stacktrace bei erwarteten Fehlern.
- **Umwandlung:** `encode`, `decode`, `verify` rufen ein austauschbares Protokoll `Transcoder` auf. Solange Codec/Video fehlen, ist die Standardimplementierung "nicht verfügbar" und liefert `Error: … not implemented yet`, Exit 1 (nach allen Prüfungen).

## Akzeptanzkriterien
1. **Given** `vidstore --help`, **Then** erscheinen alle fünf Befehle mit Kurzbeschreibung; **Given** `vidstore <befehl> --help`, **Then** erscheinen Argumente, alle Optionen mit Wertebereich/Standard und ein Beispiel.
2. **Given** `encode IN OUT.mp4 --preset youtube --cell-size 16 …`, **When** gültig, **Then** erhält der `Transcoder` ein Profil aus Preset mit den überschriebenen Werten (Test mit Fake).
3. **Given** ein ungültiger Wert (Grenzwert beidseitig), unbekanntes Preset, falsches `--resolution`, **Then** Exit 1, Meldung nennt Wert und erlaubten Bereich, der `Transcoder` wird nicht aufgerufen.
4. **Given** Eingabe fehlt/ist ein Ordner, Ausgabe existiert ohne `--force`, Ausgabeordner fehlt, Ausgabe endet nicht auf `.mp4`, **Then** Exit 1 mit eigener Meldung, `Transcoder` nicht aufgerufen.
5. **Given** Ausgabe = Eingabe (auch mit `--force`, auch über einen anderen Pfad zur selben Datei), **Then** Exit 1; bei `decode` gilt dasselbe für Ausgabe = Video. (Ausgabeschutz; Datenverlust im ersten Anlauf.)
6. **Given** `info FILE`, **Then** werden Nutzbytes/Bild, Zahl der Frames, Videodauer und Profil ausgegeben (Zahlen gegen von Hand gerechnete Werte getestet); `presets` listet alle Presets mit Werten und Nutzbytes/Bild.
7. **Given** `verify FILE VIDEO`, **When** der `Transcoder` Übereinstimmung meldet, **Then** Exit 0, sonst Exit 1 mit Meldung.
8. **Given** der `Transcoder` wirft einen `VidstoreError`, **Then** kurze Meldung auf stderr, Exit 1, kein Stacktrace.

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| `--cell-size 3` / `4` / `64` / `65` | 3 und 65 abgelehnt, 4 und 64 gültig |
| `--fps 0` / `1` / `60` / `61` | 0 und 61 abgelehnt |
| `--repeat 0` / `10` / `11` | 0 und 11 abgelehnt |
| `--fec 1` / `2` / `254` / `255` | 1 und 255 abgelehnt |
| `--color 0` / `4` | abgelehnt |
| `--resolution 1921x1080`, `1920`, `axb`, `1920x` | abgelehnt (ungerade, kein `WxH`) |
| Profil ohne Platz für ein Nutzbyte (z. B. 64x64, Zelle 64) | Fehler mit Hinweis, Zelle verkleinern/Auflösung erhöhen |
| Leere Eingabedatei | `info`: 0 DATA-Frames; `encode` wird nicht abgelehnt |
| Eingabe, Ausgabe vertauscht (`encode video.mp4 datei.txt`) | Ausgabe ohne `.mp4` abgelehnt |
| Ausgabe über Symlink/`./`-Pfad auf die Eingabe | als dieselbe Datei erkannt |
| `decode` ohne OUTPUT | `Transcoder` bekommt `None` und wählt den gespeicherten Namen |
| `info` auf Ordner/nicht vorhandene Datei | Exit 1 |

## Nicht im Scope
`--carrier`/`--strength`; `info` auf ein Video (braucht Decoder); Fortschrittsbalken; Konfigurationsdateien; eigentliche Umwandlung (Story 3, 4, 6).

## Entscheidungen (vom Agenten getroffen, Team bestätigt noch)
1. Sprache der CLI-Texte: Englisch (Code und Hilfe), Dokumentation Deutsch.
2. Nicht verfügbare Umwandlung wird ehrlich gemeldet, nicht vorgetäuscht.
3. `Transcoder` als Protokoll im `cli`-Layer, später durch die echte Pipeline (codec + video) ersetzt; Fake in Tests.
4. Das Platzhalter-`hello` aus dem Walking Skeleton entfällt (samt `domain/greeting.py` und Tests).
5. Presetwerte siehe oben; endgültig nach Messung (Story 6).
6. Ausgabe muss auf `.mp4` enden.

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
| 2026-11-13 | Standard-Backend ist `VideoTranscoder` (Spec 06) statt "not implemented yet"; Test `test_without_a_backend_the_commands_say_so_after_all_checks` ersetzt durch Ende-zu-Ende-Tests | Umwandlung existiert jetzt (Spec noch nicht freigegeben, daher kein formaler Änderungsfall, aber offen vermerkt) |
