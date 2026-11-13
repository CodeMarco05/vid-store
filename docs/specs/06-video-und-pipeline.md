# Spec 06 – Video-Adapter und Umwandlung (encode, decode, verify)

**Status: ENTWURF, umgesetzt, nicht freigegeben.** Vom Agenten (Claude) für Marco Brandt entworfen und auf Wunsch direkt umgesetzt („Video-Adapter mit PyAV-Writer und -Reader, Encode und Decode, alles testbar“). Mit **(A)** markierte Punkte hat der Agent entschieden; Team bestätigt noch. Freigabe (Namen + Datum) fehlt.

## Bezug
Backlog: Story 0 (Datei → mp4 → Datei über die CLI), Story 4 (blockweise, `.part` + atomares Umbenennen), Story 5 (Umwandlung selbst), Story 7 (`verify`, Fehlermeldungen) · Komponenten: `video/writer.py`, `video/reader.py` (einziger Ort mit PyAV), `cli/transcoder.py` (neu, echte Umsetzung des Ports `Transcoder`), `cli/app.py` (Standard-Backend). Nutzt Spec 05 (Strom). Ändert Spec 03 (siehe unten).

## Story
Als Nutzer:in will ich `vidstore encode DATEI OUT.mp4` und `vidstore decode OUT.mp4` aufrufen und meine Datei bitgenau zurückbekommen, und nie eine halbe oder falsche Datei auf der Platte finden.

## Video-Adapter (`video/`)
- `write_video(frames, path, fps) -> int`: schreibt RGB-Bilder (`h × w × 3`, `uint8`) als mp4, gibt die Zahl der Bilder zurück. Codec **H.264 (`libx264`), CRF 18, `yuv420p`**, konstante fps, Container immer `mp4` (auch wenn der Dateiname auf `.part` endet). Größe aus dem ersten Bild.
- `read_video(path) -> Iterator[Image]`: liefert die Bilder des ersten Videostroms als RGB, eins nach dem anderen (konstanter Speicher).
- Der Adapter kennt weder Raster noch Strom (nur Bilder); import-linter erzwingt das (A).
- Fehler: neue Klasse `VideoError(VidstoreError)` (A) für „kann nicht geschrieben/gelesen werden“ (keine Videodatei, kein Videostrom, beschädigt, Ordner fehlt). Ungültige Bilder (keine Bilder, falsche Form/Typ, ungerade Größe, Größe ändert sich) → `InvalidParameterError`.

## Umwandlung (`cli/transcoder.py`, `VideoTranscoder`)
Writer und Reader werden hineingereicht (Standard: PyAV), damit Fehlerfälle ohne echtes Video testbar sind (A).

**encode(source, target, profile, verify)**
1. `file_info` (Lesedurchlauf 1: Größe, sha256); Name = Dateiname der Eingabe.
2. Strom (Spec 05) → `write_video` nach `<target>.part` (Lesedurchlauf 2, Chunk für Chunk).
3. Wenn `verify`: `.part` wieder lesen und decodieren; Größe + sha256 müssen stimmen, sonst `StreamError("self-check of the new video failed: …")`.
4. Erst dann `os.replace(.part, target)`. Bei **jedem** Fehler wird `.part` gelöscht; ein vorhandenes `target` (mit `--force`) bleibt dann **unverändert**.
5. `<target>.part` darf nicht die Eingabe sein (`InputError`) – sonst würde sie überschrieben (Ausgabeschutz wie Spec 03).

**decode(video, target)**
1. Ziel-Ordner = Ordner von `target`, ohne `target` das aktuelle Verzeichnis (A).
2. Daten in eine versteckte Teildatei `.<video>.vidstore.part` in diesem Ordner, danach Größe + sha256 (Spec 05).
3. Ohne `target`: Name aus dem Video (geprüft, ohne Pfadanteile). Existiert die Datei schon, `InputError` – ohne OUTPUT wird **nie** überschrieben, auch nicht mit `--force` (A; Abhilfe: OUTPUT angeben).
4. `os.replace` auf das Ziel, Rückgabe des Pfads. Bei jedem Fehler wird die Teildatei gelöscht, es entsteht keine Ausgabe.

**verify(source, video) -> bool**: Video vollständig decodieren (nichts schreiben), dann Größe + sha256 mit der Datei vergleichen. Der gespeicherte Name zählt nicht (umbenannte Datei passt trotzdem) (A). Kaputtes oder fremdes Video → Fehler mit Meldung (nicht `False`), damit „passt nicht“ und „nicht lesbar“ unterscheidbar bleiben.

## Änderung an Spec 03
Die CLI nutzt jetzt standardmäßig `VideoTranscoder`. Der Satz „Standardimplementierung … liefert `not implemented yet`“ entfällt, und der zugehörige Test wird ersetzt durch: „ohne Fake arbeiten `encode`/`decode`/`verify` wirklich“ (Ende-zu-Ende-Tests). Der Test wird **bewusst geändert, weil sich die Spec ändert**, nicht um grün zu werden.

## Akzeptanzkriterien
1. **Given** Bilder einer Größe, **When** `write_video` dann `read_video`, **Then** gleiche Zahl, Größe und `uint8`-RGB; Datei ist mp4 mit H.264, `yuv420p`, gewünschter fps.
2. **Given** ein Strom (Spec 05) für 1, 2 und 3 Bit, **When** über echtes mp4 geschrieben und gelesen, **Then** bitgenau zurück (kleines Profil schnell; `bw-hd`, `color-hd`, `youtube` als `slow`).
3. **Given** keine Bilder / Bilder unterschiedlicher Größe / ungerade Größe / falscher Typ, **Then** `InvalidParameterError`; **Given** fehlender Ordner, **Then** `VideoError`.
4. **Given** eine Textdatei, leere Datei oder fehlende Datei als Video, **Then** `VideoError` („not a readable video“).
5. **Given** `encode` + `decode` über `VideoTranscoder`, **Then** bitgenau, auch für 0 Byte; danach liegt keine `.part`-Datei herum.
6. **Given** ein Fehler während des Schreibens oder der Selbstprüfung (Fake-Writer/-Reader), **Then** kein `target`, keine `.part`; ein vorher vorhandenes `target` ist unverändert.
7. **Given** ein Video, dessen Bilder beim Lesen verfälscht werden (Fake-Reader), **When** `encode` mit Prüfung, **Then** `StreamError` „self-check…“; ohne Prüfung (`--no-verify`) wird es geschrieben.
8. **Given** `decode` ohne OUTPUT, **Then** Datei mit gespeichertem Namen im aktuellen Ordner; existiert sie schon, `InputError` und nichts geändert.
9. **Given** `decode` eines Nicht-vidstore-Videos, **Then** `StreamError` („no vidstore header found“), keine Ausgabe, keine Teildatei.
10. **Given** `verify` mit gleicher Datei (auch umbenannt) → `True`; andere Datei → `False`; Nicht-vidstore-Video → Fehler.
11. **Given** `vidstore encode` und `vidstore decode` über die CLI ohne Fake, **Then** bitgenau, Exit 0; `verify` Exit 0 bzw. 1.
12. **Given** `<target>.part` ist die Eingabe, **Then** `InputError`, Eingabe unverändert.
13. **Laufzeit (slow):** 1 MB mit `bw-hd` encode + decode in unter 60 s auf dem Entwicklerrechner (Messwert im Log festhalten).

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| Leere Eingabe | Video mit BOOT + META, Decode liefert 0 Byte |
| `--force` und Fehler beim Encode | altes Ziel bleibt erhalten (atomares Ersetzen) |
| Übrige `.part` aus einem Abbruch | wird beim nächsten Lauf überschrieben |
| Abbruch mitten im Decode (Video zu kurz) | `StreamError` mit fehlenden Frames, keine Ausgabe |
| mp4 mit falscher Endung (`.part`) | wird trotzdem als mp4 geschrieben/gelesen |

## Nicht im Scope
Rückskalierung (Story 8), echte Plattform-Neukodierung/YouTube (Story 6), Fortschrittsanzeige, Trägerfilm, Audio, paralleles Rendern, `info VIDEO`.

## Entscheidungen (vom Agenten getroffen, Team bestätigt noch)
| # | Entscheidung | Alternative |
|---|---|---|
| V1 | Writer/Reader als einfache Funktionen, in `VideoTranscoder` hineingereicht | Klassen mit Protokoll; feste Kopplung |
| V2 | x264-Voreinstellung `medium` (Standard von x264), CRF 18 | `veryfast` (schneller, größere Datei) |
| V3 | `decode` ohne OUTPUT schreibt ins aktuelle Verzeichnis und überschreibt nie | neben das Video; mit `--force` überschreiben (bräuchte `force` im Port) |
| V4 | `verify` ignoriert den gespeicherten Namen | Name muss passen |
| V5 | Neue Fehlerklasse `VideoError` | `InputError` mitbenutzen |
| V6 | import-linter-Regel: `video` importiert weder `codec` noch `cli` | nur Konvention |
| V7 | Kleine Video-Tests (480×320) laufen immer, also auch in CI; große Presets als `slow` | alle Video-Tests `slow` |

## Bei der Umsetzung festgestellt
- Messung (Kriterium 13): 1 MB mit `bw-hd` ≈ 17 s Encode inkl. Selbstprüfung, ≈ 7 s Decode; Grenze 60 s eingehalten. Reed-Solomon in reinem Python ist der größte Anteil.
- PyAV öffnet die Ausgabedatei erst beim ersten Schreiben; Fehler wie „Ordner fehlt“ kommen deshalb aus der Schreibschleife und werden dort in `VideoError` übersetzt.
- Mutationsprobe ergänzte den Test „Teildatei liegt neben dem Ziel“ (atomares Ersetzen).

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
