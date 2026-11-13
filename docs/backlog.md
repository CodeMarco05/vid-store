# Backlog – vidstore

Reihenfolge = Entscheidung des Teams (oben zuerst). Jede Story vertikal geschnitten, mit 2–3 testbaren Akzeptanzkriterien.
Sobald eine Spec existiert, leben die Kriterien dort; hier bleibt Story + Link. Stand: 2026-11-13. Haken = umgesetzt und durch Tests belegt.

## Story 0 – Walking Skeleton
Als Team will ich die dünnste Scheibe durch alle Komponenten, die mit einem Befehl baut, testet und startet, damit wir von Tag 1 lauffähig sind.
- [x] Build/Test/Start mit einem Befehl, im README dokumentiert (`just check`, `uv run vidstore hello`)
- [ ] Datei → mp4 → Datei für eine winzige Datei (S/W, ohne Fehlerkorrektur) über CLI `encode`/`decode`, byte-identisch
- [ ] Pipeline grün: `.gitlab-ci.yml` (Stufen `lint`, `test`, JUnit-Bericht) ist angelegt; erster grüner Lauf auf dem Server noch abzuwarten

## Story 1 – Chunking und Frame-Nachricht
Als Entwickler:in der Pipeline will ich eine Datei in gleich große Stücke zerlegen und jedes Stück mit Header und Prüfsumme in einen Block fester Größe verpacken (und zurück), damit Beschädigungen erkannt werden.
- Spec: [`01-chunking-und-framing.md`](specs/01-chunking-und-framing.md) (Entwurf, Freigabe ausstehend)
- Status: umgesetzt in `domain/chunking.py`, `domain/header.py`; noch nicht in CLI/Codec eingebunden.

## Story 2 – Fehlerkorrektur (Reed-Solomon)
Als Nutzer will ich, dass kleine Bildfehler korrigiert und zu große Schäden laut gemeldet werden, damit ich nie unbemerkt falsche Daten bekomme.
- Spec: [`02-fehlerkorrektur.md`](specs/02-fehlerkorrektur.md) (Entwurf, Freigabe ausstehend)
- Status: umgesetzt in `domain/fec.py` (verschränkte RS-Blöcke, austauschbar über `ErrorCorrector`); noch nicht in CLI/Codec eingebunden.

## Story 3 – Raster (Codec): Bytes ↔ Pixelzellen
Als Nutzer will ich, dass ein Block als Raster großer Zellen in ein Bild geschrieben und wieder gelesen wird, damit die Daten ein Videobild tragen.
- [x] Round trip Block → Bild → Block für 1, 2 und 3 Bit/Zelle, auch wenn die Zelle die Auflösung nicht teilt
- [x] Lesen aus der Zellmitte mit Schwellenwert; robust gegen Rauschen, weiche und zerstörte Zellkanten, Kontrastverlust (1 und 3 Bit)
- [x] Kapazität (Bytes je Bild) berechnet und getestet (`domain/capacity.grid_shape`)
- [ ] Einbindung in Strom und Video (nächste Teilschritte)
- Strom: Spec [`05-strom.md`](specs/05-strom.md) (Entwurf, umgesetzt, Freigabe ausstehend): `domain/records.py` (BOOT/META), `codec/stream.py` (Bilderfolge ↔ Datei, Wiederholung, Lücken, sha256); im Speicher getestet, Video folgt (Teilschritt 3)
- Spec: [`04-raster.md`](specs/04-raster.md) (Entwurf, Freigabe ausstehend). Bekannte Grenze: 2 Bit nicht robust gegen Kontrastverlust.

## Story 4 – Streaming und sichere Ausgabe
Als Nutzer will ich sehr große Dateien verarbeiten, ohne dass Speicher oder halbe Ausgaben zum Problem werden.
- [ ] Eingabe wird blockweise gelesen, ein Frame nach dem anderen (Test auf beschränkten Speicher) – Strom erfüllt das schon (Test `test_encode_reads_one_chunk_at_a_time`), Pipeline mit Video noch offen
- [ ] Ausgabe über `.part` und atomares Umbenennen
- [x] Ausgabe nie = Eingabe/Video, auch mit `--force` (Prüfung in `cli/pipeline.py`, Spec 03)
- Spec: noch nicht angelegt

## Story 5 – Presets und Optionen
Als Nutzer will ich Farbtiefe, Zellgröße, Auflösung, fps, Wiederholung und Fehlerkorrektur wählen oder ein Preset nehmen, damit ich Datenrate gegen Robustheit abwägen kann.
- [x] Presets `bw-hd` (Standard), `bw-4k`, `color-hd`, `youtube`; Optionen überschreiben das Preset
- [x] Ungültige Werte (Grenzwerte beidseitig) werden mit klarer Meldung abgelehnt; `info` zeigt Größe/Dauer vorab
- [ ] Umwandlung selbst (braucht Story 3 und 4); bis dahin meldet die CLI ehrlich "not implemented yet"
- Spec: [`03-cli.md`](specs/03-cli.md) (Entwurf, Freigabe ausstehend; CLI-Befehle, Hilfe, Optionen, Ausgabeschutz)

## Story 6 – `youtube`-Preset und Robustheitstest
Als Nutzer will ich ein Preset, das eine Plattform-Neukodierung übersteht.
- [ ] Test mit ffmpeg-Neukodierung (CRF ~40) dekodiert byte-identisch (`slow`)
- [ ] Bewusst schwaches Preset scheitert mit klarer Meldung
- [ ] Manuelle Abnahme mit echtem Upload (Woche 8 / Demo)

## Story 7 – `verify`, `info`, Fortschritt, Fehlermeldungen
Als Nutzer will ich Videos prüfen und verständliche Fehler sehen.
- [ ] `verify DATEI VIDEO` vergleicht ohne Ausgabedatei
- [x] Fehlende Eingabe, vorhandene Ausgabe ohne `--force`: eigene Meldung und Exit 1 (Spec 03); `verify`-Befehl und Hilfe stehen
- [ ] Kein vidstore-Video, echter Vergleich (braucht den Decoder)

## ─── MVP-Linie (alles darüber bis Woche 8 fertig, darunter nur wenn Zeit bleibt) ───

## Story 8 – Rückskalierung
- [ ] Decoder skaliert übliche Plattformgrößen (1080p → 720p/480p) zurück (Test mit ffmpeg)
- [ ] Später: Zuschnitt erkennen, gedroppte Frames reparieren

## Story 9 – Binary und README
- [ ] `just build` erzeugt ein einzelnes Programm (PyInstaller); `just test-binary` testet es

## Story 10 – Trägerfilm (`--carrier`)
- [ ] Ergebnis sieht wie der Film aus, Datei trotzdem vollständig rückholbar, Decoder braucht den Film nicht
- [ ] Ausgabe nie der Film oder die Eingabe

## Story 11 – Optionale Beschleunigung
- [ ] Frames parallel rendern, abgebrochene Encodes fortsetzen
