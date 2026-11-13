# Projekt-Briefing (für Claude und andere Agenten-Sessions)

Zweck: Damit jede neue Session das Projekt ohne Vorwissen sauber aufbauen kann. Das hier ist die **Wissensbasis aus dem ersten Anlauf**, bewusst *ohne* dessen Code, Historie und Tagebuch. Der erste Anlauf zählt nicht (Feedback: neu anfangen). Dieses Repo startet sauber; nichts aus dem alten Ordner wird kopiert oder importiert.

> **Status der Idee: Kandidat "vidstore", noch nicht bestätigt.** Marco und Carlo bestätigen die Idee (und die offene Frage "Persistente Daten", siehe §9), bevor `docs/steckbrief.md` ausgefüllt wird. Bis dahin ist dies ein Entwurf, kein Beschluss.
> Alter Anlauf (nur zum Nachlesen, nicht Teil dieses Repos, nicht übernehmen): `~/Documents/software-entwicklung-pp`.

Kursregeln: `requirements.md`. Prozess und Git-Regeln: `CLAUDE.md`, `AGENTS.md`.

---

## 1. Idee in einem Satz
`vidstore`: ein Kommandozeilenwerkzeug, das **jede Datei als mp4-Video aus Pixelrastern** speichert und **bitgenau wieder herstellt**, auch nach einer verlustbehafteten Neu-Kodierung durch eine Videoplattform (z. B. YouTube). Optional sieht das Ergebnis wie ein beliebiger Film aus (`--carrier`), die Datei steckt in dessen Pixeln.

Charakter: Experiment ("cooles Projekt zum Ausprobieren"), keine Produktivsoftware. Grenzen ausloten: Bits pro Bild, überlebte Kompression, Zellgröße, Fehlerkorrektur, Wiederholung. Nebennutzen: Videoplattform als kostenloser Cloud-Speicher (Nutzungsbedingungen beachten, nur Experiment).

**Gegen den Kurs-Warnhinweis:** keine Kartei-Kopie, eigene Entscheidungen reichlich vorhanden.

## 2. Wie es funktioniert (Konzept)
- Jedes Videobild ist ein Raster großer, einfarbiger **Zellen**. Eine Zelle trägt 1 Bit (Schwarz/Weiß, `bw`), 2 Bit (4 Graustufen, `gray`) oder 3 Bit (je Bit R/G/B, 8 Farben, `color`).
- Decoder liest nur die **Zellmitte** und schwellt (bw: 128; gray: 3 Grenzen; color: je Kanal). Größere Zellen = robuster, weniger Daten.
- Schutz: Reed-Solomon pro Block (verschränkt im Frame), CRC32 je Frame, sha256 + Größe der ganzen Datei im Stream-Header.
- Grundsatz: **lieber lauter Fehler als falsche Datei.** Nie unbemerkt falsche Daten ausgeben.
- Kein Zustand zwischen Läufen: Eingabe = Dateipfad, Ausgabe = Dateipfad; alles Nötige zum Decodieren steht im Video.

## 3. Wo liegt was (Schichten) – Zielstruktur

```
src/vidstore/
  domain/   reine Fachlogik, kein I/O, keine Bilder, kein CLI, kein av
    profiles.py   Profile/Presets, Validierung (Zelle, Auflösung, fps, Wiederholung, Parität, Stärke)
    capacity.py   wie viele Nutzbytes pro Frame, Frame-/Dauerberechnung
    chunking.py   Datei -> gleich große Stücke, Padding des letzten
    header.py     Frame-Header (Sync, Typ, Index, Länge, CRC), Stream-Metadaten (Name, Größe, sha256), BOOT-Record
    fec.py        Reed-Solomon-Kapselung, Verschränkung
    errors.py     VidstoreError + Unterklassen (erwartbare Fehler)
  codec/    Bytes <-> Pixelraster (numpy); darf av NICHT importieren
    grid.py           Zellraster, Rand/Schachbrett, Schwellen
    frame_encoder.py  Nachricht -> Bild
    frame_decoder.py  Bild -> Nachricht (Mitte abtasten, Rückskalierung)
    stream.py         iter_stream_frames (BOOT/META/DATA inkl. Wiederholung), StreamDecoder
  video/    einziger Ort mit PyAV (av)
    writer.py   mp4 schreiben (H.264, libx264, CRF 18, yuv420p, konstante fps)
    reader.py   Frames lesen
    carrier.py  Trägerfilm als endlose Frame-Quelle (später)
  cli/      dünn: Typer-Befehle (app.py), Anwendungsfälle + Prüfungen + Meldungen (pipeline.py)
tests/      spiegelt die Schichten: domain/ codec/ video/ cli/
```
Abhängigkeiten nur nach unten: `cli -> codec/video -> domain`. **Automatisch prüfen** (import-linter): domain importiert nichts aus codec/video/cli; nur `video` importiert `av`. Fehlermeldung muss Regel und Abhilfe nennen.

## 4. Was passiert wo (Abläufe)

**Frame (eine Nachricht pro Bild):** `Sync 0xA5 | Typ | Index u32 | Länge u32 | CRC32 u32 | Nutzdaten`. Typ = `BOOT` (Einstellungen), `META` (Dateiname, Größe, sha256; msgpack/msgspec, ggf. mehrere Frames), `DATA` (Inhalt). Das **Sync-Byte** ist nötig: ein weißes/leeres Bild ist sonst per Reed-Solomon zum Nullwort korrigierbar und crc32(nichts)=0 → gälte als gültiger leerer Frame (echter Fehler im ersten Anlauf, Regressionstest Pflicht).
**Strom:** `BOOT x4 | META x m | DATA x d`, jeder logische Frame `repeat`-mal gezeigt (einstellbares "Flackern"). BOOT: festes Layout ohne Vorwissen lesbar (bw, Zelle 16, Parität 32, Bildauflösung); enthält Farbtiefe, Zellgröße, fps, Wiederholung, Parität, Metadatenlänge, Originalauflösung, Trägerflag, Stärke, Formatversion.
**Fehlerkorrektur:** Blöcke ≤255 Byte (davon `nsym` Parität), im Frame verschränkt; bis `nsym/2` falsche Bytes je Block korrigierbar; darüber scheitert der Frame laut. `--fec` Standard 32, `youtube` 64.

**Encode:** (1) Pipeline prüft Eingabe, Optionen, Ausgabepfad. (2) Lesedurchlauf 1: sha256 + Größe → exakte Framezahl/Dauer (`info` zeigt vorab). (3) `iter_stream_frames` liefert Frame für Frame (konstanter Speicher). (4) Writer schreibt nach `<out>.part`. (5) **Selbstvalidierung:** `.part` wird decodiert, sha256 verglichen; nur bei Treffer `os.replace` auf Ausgabe, sonst aufräumen + Exit 1. `--no-verify` überspringt das.
**Decode:** BOOT suchen (bis 300 Frames, sonst "kein vidstore-Header") → bei kleinerer Auslieferung (720p/480p) übliche Größen gleichen Seitenverhältnisses probieren, danach bilinear (numpy) auf Originalauflösung zurück → pro Frame Sync/Länge/CRC prüfen, RS korrigieren, Kopien und restliche BOOT-Frames überspringen, fehlende Indizes melden → in `<out>.part` schreiben → Größe+sha256 prüfen → erst dann umbenennen. Ausgabename optional (sonst gespeicherter Name).

**Trägerfilm (`--carrier`, optional, spät):** Differenzcodierung: zwei Nachbarzellen = 1 Symbol; `Mitte` = Filmwert (begrenzt auf [Stärke, 255−Stärke]), `links = Mitte ± Stärke`, `rechts = Mitte ∓ Stärke`; Decoder vergleicht nur Nachbarn → braucht Film nicht. `--strength` 8–120 (Standard 32). Film wird per Cover-Zuschnitt skaliert, nach Zeitstempel auf fps abgebildet, geloopt/gekürzt (Daten bestimmen die Länge). BOOT-Frames bleiben reines S/W ohne Film. Kapazität etwa halbiert.

## 5. CLI
```
vidstore encode <datei> <out.mp4> [--preset NAME] [--color 1|2|3] [--cell-size N] [--resolution WxH]
                                  [--fps N] [--repeat N] [--fec N] [--carrier film.mp4] [--strength N] [--force] [--no-verify]
vidstore decode <video.mp4> [<out>]
vidstore verify <datei> <video.mp4>
vidstore info   <datei|video>      # Kapazität, Dauer, Profil, sha256
vidstore presets
```
Presets: `bw-hd` (Standard), `bw-4k`, `color-hd`, `youtube` (1080p, S/W, Zelle 16, 30 fps, Wiederholung 2, FEC 64). Jede Option überschreibt das Preset. Erwartbare Fehler → eigene Klasse → kurze Meldung + Exit 1, kein Stacktrace. Ausgabe nie = Eingabe/Träger/zu dekodierendes Video, **auch nicht mit `--force`** (Datenverlust im ersten Anlauf durch vertauschte Argumente).

## 6. Testbare Fachregeln (Kurskriterium ≥ 3, mit Randfällen)
| Regel | Randfälle |
|---|---|
| Kapazität/Dauer je Profil | Zelle teilt Auflösung nicht (Rest bleibt weiß), zu kleines Bild (mind. 1 Nutzbyte), Farbtiefe 1/2/3, Wiederholung verlängert |
| Chunking | leere Datei, 1 Byte, genau 1 Frame, 1 Frame + 1 Byte, Padding |
| Fehlerkorrektur | kein Schaden, genau am Limit, darüber → laut scheitern |
| Frame-Header | leeres Bild ≠ Frame, abgeschnitten, falsche CRC, fehlender Index |
| Profil-Validierung | Grenzwerte beidseitig (Stärke 8/120 ok, 7/121 nicht), unbekanntes Preset |
| Ausgabeschutz | `--force` ändert nichts, vertauschte Argumente |
| Integrität | sha256/Größe weicht ab, Video endet zu früh, mehr Daten als angekündigt |

## 7. Technologie (Vorschlag aus Anlauf 1, im neuen Anlauf neu bestätigen)
Python 3.13 + uv · Typer (CLI) · numpy · PyAV (`av`, ffmpeg im Wheel) · reedsolo · msgspec · stdlib `struct`/`zlib`/`hashlib` · Tests: pytest, Hypothesis, pytest-cov; ffmpeg-CLI nur als Test-Werkzeug (Kompressionssimulation) · ruff, mypy strict, import-linter · `just` als Einstieg (`just check` = ein Prüfbefehl: ruff, mypy, import-linter, pytest) · PyInstaller für Binary · Woche 8: pip-audit, pip-licenses, gitleaks.
Neue Abhängigkeiten nur nach Diskussion; jede prüfen (existiert, nötig, aktuell, Lizenz). **Lizenz:** PyAV bündelt ffmpeg/x264 (GPL-Anteile möglich) → vor Weitergabe des Binaries klären (Fallback: LGPL-Encoder).
Der Stack ist eine Teamentscheidung (Entscheidungsprotokoll in `docs/architektur.md`); hier steht nur, was funktioniert hat.

## 8. Story-Reihenfolge (maßgeblich: `docs/backlog.md`; Team entscheidet)
0 Walking Skeleton · 1 Chunking + Frame-Nachricht (Spec 01, umgesetzt) · 2 Fehlerkorrektur Reed-Solomon (Spec 02, umgesetzt) · 3 Raster/Codec · 4 Streaming + sichere Ausgabe · 5 Presets/Optionen · 6 `youtube`-Preset + Robustheitstest · 7 `verify`/`info`/Fehlermeldungen — **MVP-Linie** — 8 Rückskalierung · 9 Binary · 10 Trägerfilm · 11 Beschleunigung.
Stand 2026-11-13: Chunking, Frame-Header und Fehlerkorrektur sind als eigenständige, austauschbare `domain`-Module implementiert und getestet (siehe `docs/architektur.md`, Abschnitt Datenformat und Fehlerkorrektur).

## 9. Offene Entscheidungen (vor Steckbrief klären)
1. **Persistente Daten (Kurskriterium 1).** Anlauf 1 hatte bewusst keine Datenbank ("zustandslos") und wollte das mit dem Dozenten klären; ob das mit zum Neustart-Feedback gehört, ist **nicht bekannt**. Marco fragen / Feedback nachlesen. Optionen, die das Team entscheiden muss: (a) Abweichung mit Dozent abstimmen; (b) echten Persistenzteil ergänzen, z. B. SQLite-Bibliothek für Jobs/Presets/Messreihen ("Experiment-Log": Profil → gemessene Kapazität/Überlebensrate bei CRF X); (c) anderes Projekt. Der Agent hatte in Anlauf 1 SQLite für Presets/Job-Historie vorgeschlagen, das Team lehnte ab. Nicht eigenmächtig entscheiden.
2. Zielplattform-Preset: 1080p30 oder 720p? (Fehlerkorrektur-Standard `nsym` 32/`youtube` 64 ist Vorschlag.)
   *Entschieden 2026-11-13 (Agent, Team bestätigt noch):* Fehlerkorrektur = Reed-Solomon mit `reedsolo`, verschränkt (Spec 02).
3. Teamnamen und Stand-Datum für Steckbrief (Marco Brandt, Carlo Derouaux).
4. Abstimmung der Idee mit dem Dozenten (Woche 4).

## 10. Lehren aus Anlauf 1 (Fehler des Agenten – diesmal vermeiden)
- Gerüst-Stubs: unvollständige Docstrings → ruff/mypy vor dem Commit laufen lassen. `git add -A` nahm einen Kursordner mit auf → **Dateien gezielt stagen**, vor dem Commit `git status`/`git show --stat` prüfen.
- Blankes Bild galt als gültiger Frame → Sync-Byte + Regressionstest.
- BOOT-Kopien wurden als Datenframes gelesen, wenn das Datenprofil dem BOOT-Layout glich → Regressionstest.
- Rückskalier-Suche skalierte jeden Frame eines Nicht-vidstore-Videos bis 4K (minutenlang) → Kandidaten nur für die ersten Frames; Hot-Paths sofort mit Laufzeittest absichern.
- Testhelfer mit Python-Pixelschleifen (>2 min) → vektorisieren (numpy).
- `--force` prüfte nur "Ausgabe existiert", nicht "Ausgabe ist Eingabe" → bei jedem Befehl mit mehreren Dateiargumenten und Überschreiben sofort fragen: was passiert bei vertauschten Argumenten?
- PyInstaller-Binary mit `cli/app.py` als Einstieg druckte nichts (`app()` nie aufgerufen) → Smoke-Test fürs Binary (`just test-binary`); bei "geht nicht" zuerst Bauart/Version erfragen.
- `just`-Rezepte: optionaler Positionsparameter fing `--force` ab → Variablen/`*OPTIONS` statt Positionsparameter.
- Fehler wurden meist durch Tests bemerkt, nicht durch Lesen → Tests zuerst, Diff-Review ernst nehmen.
- Spec wurde nach Umsetzung nur von einer Person freigegeben und nach dem Code geschrieben → diesmal: **Spec vorher, Freigabe beider Teammitglieder (Namen + Datum)**, dann Tests, dann Code.
- Das Persistenz-Kriterium wurde erst spät adressiert → früh klären (§9).
- Messungen (Stärke, Robustheit) nur mit synthetischem Träger → mit echtem Film prüfen.

## 11. Dokumentationspflichten (Erinnerung)
Nach jedem Schritt: Eintrag in `project-course/entries/`; Tagebuch-Entwurf für `docs/tagebuch.md` (Autor schreibt unter eigenem Namen); Architekturentscheidungen ins Entscheidungsprotokoll, **inkl. abgelehnter Agent-Vorschläge**; mindestens eine bewusste Entscheidung gegen den Agenten (Diary-Kriterium) sichtbar machen. Commits nur auf Ansage; beide Personen committen unter eigenem Namen.
