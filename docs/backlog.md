# Backlog – vidstore

Reihenfolge = Entscheidung des Teams (oben zuerst). Jede Story vertikal geschnitten, mit 2–3 testbaren Akzeptanzkriterien.
Sobald eine Spec existiert, leben die Kriterien dort; hier bleibt Story + Link. Stand: 2026-12-06 (Abschluss). Haken = umgesetzt und belegt; wo der Beleg kein automatischer Test ist (Messung, externer Test), steht das dabei. Nicht Umgesetztes wurde gestrichen.

## Story 0 – Walking Skeleton
Als Team will ich die dünnste Scheibe durch alle Komponenten, die mit einem Befehl baut, testet und startet, damit wir von Tag 1 lauffähig sind.
- [x] Build/Test/Start mit einem Befehl, im README dokumentiert (`just check`, `uv run vidstore hello`)
- [x] Datei → mp4 → Datei über CLI `encode`/`decode`, byte-identisch (mit Fehlerkorrektur; Ende-zu-Ende-Tests in `tests/cli/test_cli_end_to_end.py`, Spec 06)
- [x] Pipeline grün: `.gitlab-ci.yml` (Stufen `lint`, `test`, JUnit-Bericht) läuft auf dem Server grün (vom Team in GitLab bestätigt, 2026-11-13)

## Story 1 – Chunking und Frame-Nachricht
Als Entwickler:in der Pipeline will ich eine Datei in gleich große Stücke zerlegen und jedes Stück mit Header und Prüfsumme in einen Block fester Größe verpacken (und zurück), damit Beschädigungen erkannt werden.
- Spec: [`01-chunking-und-framing.md`](specs/01-chunking-und-framing.md) (Entwurf, Freigabe ausstehend)
- Status: umgesetzt in `domain/chunking.py`, `domain/header.py`; über Strom und Video in der CLI eingebunden.

## Story 2 – Fehlerkorrektur (Reed-Solomon)
Als Nutzer will ich, dass kleine Bildfehler korrigiert und zu große Schäden laut gemeldet werden, damit ich nie unbemerkt falsche Daten bekomme.
- Spec: [`02-fehlerkorrektur.md`](specs/02-fehlerkorrektur.md) (Entwurf, Freigabe ausstehend)
- Status: umgesetzt in `domain/fec.py` (verschränkte RS-Blöcke, austauschbar über `ErrorCorrector`); über Strom und Video in der CLI eingebunden.

## Story 3 – Raster (Codec): Bytes ↔ Pixelzellen
Als Nutzer will ich, dass ein Block als Raster großer Zellen in ein Bild geschrieben und wieder gelesen wird, damit die Daten ein Videobild tragen.
- [x] Round trip Block → Bild → Block für 1, 2 und 3 Bit/Zelle, auch wenn die Zelle die Auflösung nicht teilt
- [x] Lesen aus der Zellmitte mit Schwellenwert; robust gegen Rauschen, weiche und zerstörte Zellkanten, Kontrastverlust (1 und 3 Bit)
- [x] Kapazität (Bytes je Bild) berechnet und getestet (`domain/capacity.grid_shape`)
- [x] Einbindung in Strom (Spec 05) und Video (Spec 06)
- Specs: [`04-raster.md`](specs/04-raster.md) und [`05-strom.md`](specs/05-strom.md) (umgesetzt, Freigabe ausstehend); `domain/records.py` (BOOT/META), `codec/stream.py` (Bilderfolge ↔ Datei, Wiederholung, Lücken, sha256). Bekannte Grenze: 2 Bit nicht robust gegen Kontrastverlust.

## Story 4 – Streaming und sichere Ausgabe
Als Nutzer will ich sehr große Dateien verarbeiten, ohne dass Speicher oder halbe Ausgaben zum Problem werden.
- [x] Eingabe wird blockweise gelesen, ein Frame nach dem anderen (Test `test_encode_reads_one_chunk_at_a_time`; Writer/Reader arbeiten Bild für Bild)
- [x] Ausgabe über `.part` und atomares Umbenennen; bei Fehler bleibt ein altes Ziel unverändert (Spec 06)
- [x] Ausgabe nie = Eingabe/Video, auch mit `--force` (Prüfung in `cli/pipeline.py`, Spec 03)
- Spec: [`06-video-und-pipeline.md`](specs/06-video-und-pipeline.md) (Entwurf, umgesetzt, Freigabe ausstehend)

## Story 5 – Presets und Optionen
Als Nutzer will ich Farbtiefe, Zellgröße, Auflösung, fps, Wiederholung und Fehlerkorrektur wählen oder ein Preset nehmen, damit ich Datenrate gegen Robustheit abwägen kann.
- [x] Presets `bw-hd` (Standard), `bw-4k`, `color-hd`, `youtube`; Optionen überschreiben das Preset
- [x] Ungültige Werte (Grenzwerte beidseitig) werden mit klarer Meldung abgelehnt; `info` zeigt Größe/Dauer vorab
- [x] Umwandlung selbst: `VideoTranscoder` (H.264, CRF 18) mit Selbstprüfung, Spec 06. Messung: 1 MB mit `bw-hd` ≈ 17 s Encode inkl. Prüfung, ≈ 7 s Decode
- Spec: [`03-cli.md`](specs/03-cli.md) (Entwurf, Freigabe ausstehend; CLI-Befehle, Hilfe, Optionen, Ausgabeschutz)

## Story 6 – `youtube`-Preset und Robustheitstest
Als Nutzer will ich ein Preset, das eine Plattform-Neukodierung übersteht.
- [x] `youtube` übersteht eine Neukodierung mit x264 bis CRF 45, auch auf 720p/480p verkleinert, bitgenau (Messung am 2026-12-06 mit 12 KB Testdaten, einzelne Läufe, kein automatischer Test; automatisch belegt ist die Neukodierung auf 720p/480p bei CRF 28, siehe Story 8)
- [x] Bewusst schwache Einstellungen (`bw-hd` und `color-hd` bei CRF 51 oder auf 360p/480p verkleinert) scheitern laut („file metadata frames are missing or unreadable“), nie mit falschen Daten (Messung am 2026-12-06, kein automatischer Test; der Grundsatz „lieber laut als falsch“ ist durch die Tests der Specs 01, 02 und 05 belegt)
- [x] Echter Upload bei YouTube, WhatsApp und Instagram: von Marco am 2026-12-06 extern durchgeführt; Ergebnis: funktioniert wie gewollt auf allen drei Plattformen (kein automatischer Test, nicht im Repository belegt)

## Story 7 – `verify`, `info`, Fortschritt, Fehlermeldungen
Als Nutzer will ich Videos prüfen und verständliche Fehler sehen.
- [x] `verify DATEI VIDEO` vergleicht ohne Ausgabedatei (Name zählt nicht, Spec 06)
- [x] Fehlende Eingabe, vorhandene Ausgabe ohne `--force`: eigene Meldung und Exit 1 (Spec 03); `verify`-Befehl und Hilfe stehen
- [x] Kein vidstore-Video / keine Videodatei: eigene Meldung (`no vidstore header found`, `not a readable video`)

## ─── MVP-Linie (alles darüber bis Woche 8 fertig, darunter nur wenn Zeit bleibt) ───

## Story 8 – Rückskalierung
- [x] Decoder skaliert übliche Plattformgrößen (1080p → 720p/480p) zurück (Test mit swscale/PyAV und echter Neukodierung auf 720p/480p bei CRF 28, `slow`)
- Spec: [`08-rueckskalierung.md`](specs/08-rueckskalierung.md) (Entwurf, umgesetzt, Freigabe ausstehend). Grenze: Original muss eine Standardgröße sein; Suche nur in den ersten 3 Bildern.

## Story 9 – Container und README
- [x] Container: `Dockerfile` + `compose.yaml`, lokal geprüft (Weboberfläche, CLI mit eingebundenem Ordner, Compose, Health-Check); Spec [`10-container.md`](specs/10-container.md)
- [x] Manueller CI-Job `build-image` (Kaniko) lädt das Image mit kurzem Commit-Hash in die GitLab Container Registry; Job-Skript lokal gegen Test-Registry mit Passwort geprüft, erster Lauf in GitLab steht aus
- [x] README: Schnellstart lokal (uv) und mit Docker, in frischer Kopie Schritt für Schritt getestet

## Story 10 – Trägerfilm (`--carrier`)
- [x] Ergebnis sieht wie der Film aus, Datei trotzdem vollständig rückholbar, Decoder braucht den Film nicht (1 und 3 Bit über echtes mp4; nur synthetische Filme)
- [x] Ausgabe nie der Film oder die Eingabe (auch mit `--force`, auch als `.part`)
- Spec: [`07-traegerfilm.md`](specs/07-traegerfilm.md) (Entwurf, umgesetzt, Freigabe ausstehend). Auf Wunsch vor der MVP-Linie umgesetzt; Reihenfolge-Abweichung offen vermerkt.

## Story 11 – Beschleunigung durch parallele Prozesse (nur ein Versuch)
- [x] Versuch 2026-12-06, nur gemessen und nicht übernommen (Eintrag `project-course/entries/023-paralleles-rendern.md`): 1 MB, `bw-hd`, 10 Kerne. Encode ohne Selbstprüfung 9,8 s → 6,5 s (1,5×), Decode 7,6 s → 3,2 s (2,4× mit 4 Prozessen), Standard-`encode` mit Selbstprüfung 17,5 s → 10,1 s (1,7×); die parallel erzeugten Videos sind byte-identisch zum seriellen. Eine Umsetzung im Produkt gibt es nicht.

## Story 12 – Weboberfläche (`just serve`)
Als Nutzer:in will ich im Browser Dateien hochladen, mit allen Einstellungen umwandeln, zurückholen und herunterladen, ohne dass etwas liegen bleibt. (Auf Wunsch zusätzlich gebaut, außerhalb der MVP-Reihenfolge.)
- [x] `just serve` startet `http://localhost:3000` (`--port` wählbar), temporärer Arbeitsordner wird beim Beenden gelöscht
- [x] Hochladen, Liste, Herunterladen, Löschen; Grenzen 1 GB je Datei, 2 GB gesamt
- [x] Encode mit allen Optionen (inkl. Trägerfilm, Stärke, Selbstprüfung, Ausgabename), Decode, Verify als Aufträge nacheinander
- [x] Fortschritt und Restzeit je Auftrag (Balken, Phase, „noch etwa mm:ss“, voraussichtliches Ende)
- Spec: [`09-weboberflaeche.md`](specs/09-weboberflaeche.md) (Entwurf, umgesetzt, Freigabe ausstehend)

## Story 13 – Härtung nach der Sicherheitsanalyse
Als Nutzer will ich, dass fremde Dateien (manipulierte Videos, große oder viele Uploads) das Programm weder abstürzen lassen noch den Datenträger füllen. Befunde, Messungen und Beleg: [`docs/sicherheit.md`](sicherheit.md). Alle sieben Befunde sind umgesetzt. Bewusst nicht aufgenommen: Zugriff durch fremde Webseiten und `--host`-Warnung (die Weboberfläche läuft nur lokal).
- [x] S1 (hoch): Decoder zählt fehlende Bilder statt sie aufzulisten (Zusatzregel „Index über der Bildzahl“ bewusst nicht umgesetzt)
- [x] S2 (mittel): Gesamtgrenze auch für Ergebnisse, freien Datenträger prüfen (`--max-disk-mb`)
- [x] S3 (mittel): Upload-Grenze unter Sperre reservieren (parallele Uploads)
- [x] S4 (mittel): Warteschlange begrenzen, fertige Aufträge entfernen
- [x] S5 (mittel): Steuerzeichen in gespeicherten Dateinamen ablehnen (Web: durch `_` ersetzen)
- [x] S6 (niedrig): CLI fängt `OSError`, kein Traceback
- [x] S7 (niedrig): Aufträge abbrechbar (Zeitlimit bewusst nicht)
- Spec: [`11-haertung.md`](specs/11-haertung.md) (Entwurf, Abschnitt je Befund, Freigabe ausstehend)
