# Sicherheits- und Stabilitätsanalyse – vidstore

**Stand:** 2026-12-05 · **Autor:** Marco Brandt (Auftrag und Auswertung), durchgeführt mit dem Agenten (Claude Sonnet 5.5) · **Status:** Befunde gemessen; Behebung läuft Befund für Befund (siehe Spalte „Status“ und `docs/specs/11-haertung.md`). Die Analyse selbst hat am Produkt nichts geändert.
Ablauf und Prompts: `project-course/entries/021-sicherheitsanalyse.md`.

## Auftrag und Vorgehen
Auftrag: das ganze Projekt auf Stellen prüfen, an denen Sicherheitsprobleme entstehen oder die App abstürzen kann.
- Quelltext aller Schichten gelesen (`domain`, `codec`, `video`, `service`, `cli`, `web` mit Seite, `Dockerfile`, `compose.yaml`, CI).
- Verdachtsstellen **mit kleinen Skripten nachgestellt**, nicht nur vermutet. Die Skripte liegen nicht im Repository; jeder Befund soll bei der Behebung als Regressionstest festgehalten werden.
- Werkzeuge: `pip-audit` (Abhängigkeiten), `bandit` (statische Prüfung), Suche im Git-Verlauf nach Zugangsdaten.

**Angenommene Angreifer und Pannen**
1. Eine **manipulierte Videodatei**, die jemand `decode`/`verify` oder in die Weboberfläche gibt.
2. **Umgebungsfehler**: fehlende Dateirechte, voller Datenträger, sehr viele Aufträge.

Nicht im Scope: Mehrbenutzerbetrieb, Freigabe ins Netzwerk, Windows. Auf Entscheidung von Marco (2026-12-05) ebenfalls nicht betrachtet: Zugriff durch fremde Webseiten im Browser (Host/Origin/CORS, Sicherheits-Header) sowie Anmeldung und Warnung bei `--host`, weil die Weboberfläche nur über `localhost` läuft.

## Befunde
Schweregrad: **hoch** = fremde Eingabe kann Absturz, Einfrieren oder Datenzugriff erzwingen · **mittel** = Missbrauch oder Ausfall mit etwas Aufwand · **niedrig** = Komfort/Härtung.

| ID | Grad | Befund | Status |
|---|---|---|---|
| S1 | hoch | Decoder baut eine Liste aller fehlenden Bilder aus ungeprüften Angaben im Video | **behoben** (Spec 11) |
| S2 | mittel | Ergebnisse von Aufträgen zählen nicht zur Grenze (Datenträger kann volllaufen) | **behoben** (Spec 11) |
| S3 | mittel | Gesamtgrenze für Uploads lässt sich mit parallelen Uploads umgehen | **behoben** (Spec 11) |
| S4 | mittel | Warteschlange und Auftragsliste wachsen unbegrenzt | **behoben** (Spec 11) |
| S5 | mittel | Steuerzeichen im gespeicherten Dateinamen erreichen das Terminal | **behoben** (Spec 11) |
| S6 | niedrig | CLI zeigt bei Betriebssystemfehlern einen langen Traceback | **behoben** (Spec 11) |
| S7 | niedrig | Aufträge sind nicht abbrechbar, kein Zeitlimit | **behoben** (Spec 11; ohne Zeitlimit) |

### S1 – Decoder: Speicher und Zeit aus ungeprüften Angaben (hoch)
- **Ursache:** Die Dateigröße steht im META-Satz des Videos und wird nur auf `>= 0` geprüft (`domain/records.py`, `_check_info`). Daraus folgt die Zahl der erwarteten Datenbilder. `_Decoder._finish` und `_Decoder._accept` (`codec/stream.py`) erzeugen mit `self.missing.extend(range(…))` eine Liste **aller** fehlenden Indizes, um sie in der Meldung zu nennen (angezeigt werden nur 10).
- **Messung** (Profil 480×320, Zelle 8, 1 Bit; das Video endet direkt nach den Metadaten):

| Im Video behauptete Datenbilder | Spitzenspeicher | Zeit |
|---|---|---|
| 100.000 | 4,0 MB | 0,05 s |
| 500.000 | 20,0 MB | 0,21 s |
| 2.000.000 | 80,0 MB | 0,83 s |

  Das sind etwa **40 Byte je behauptetem Bild**. Bei einer behaupteten Größe von 10¹⁵ Byte lief die Messung über 5 Minuten ohne Ende und wurde abgebrochen (die Liste hätte weit mehr Einträge, als der Speicher fasst).
- **Zweiter Weg, nicht einzeln gemessen:** Ein einziges DATA-Bild mit sehr hohem Index (bis 2³² − 1, gültige CRC und Reed-Solomon sind für den Angreifer leicht herzustellen) führt in `_accept` zur gleichen Liste. Das folgt aus dem Code; hochgerechnet wären es bei 4,3 Milliarden Einträgen etwa 170 GB.
- **Wirkung:** `decode`, `verify` und Web-Aufträge können eine ganze Maschine in den Auslagerungsspeicher treiben oder abstürzen lassen. Es reicht ein Video von wenigen hundert KB.
- **Behebung (Vorschlag):** fehlende Bilder nur zählen (Anzahl plus die ersten 10 Indizes); einen DATA-Index über der Zahl der bisher gelesenen Bilder als `StreamError` ablehnen (ein echter Strom kann nicht weiter vorn sein als er lang ist).

### S2 – Ergebnisse sind unbegrenzt (mittel)
- **Messung** (200 KB Zufallsdaten, ohne Selbstprüfung): `bw-hd` 702.696 B (**3×**), `youtube` 1.172.102 B (**5×**), `color-hd` 2.139.441 B (**10×**). Mit Trägerfilm (Vorführung mit synthetischem Film): 256.200 B Text → 5.865.482 B (**≈ 23×**).
- **Ursache:** Die Grenzen (1 GB je Datei, 2 GB gesamt) gelten nur für Uploads (`Workspace._uploaded_bytes` zählt `origin == "upload"`). Ergebnisse und beliebig viele Aufträge sind frei. Ein manipuliertes Video kann beim Decodieren ebenfalls mehr Daten liefern, als es groß ist.
- **Wirkung:** Ein Upload von 1 GB kann je Auftrag etwa 10 GB erzeugen; im Container füllt das den Speicher des Containers.
- **Behebung (Vorschlag):** Gesamtgrenze für alle Dateien im Arbeitsordner, Prüfung des freien Datenträgers (`shutil.disk_usage`) vor dem Start, Auftrag mit klarer Meldung beenden, sobald die Ausgabe die Grenze überschreitet.

### S3 – Upload-Grenze durch parallele Uploads umgehbar (mittel)
- **Messung:** 5 parallele Uploads à 900 B bei einer Gesamtgrenze von 1500 B → **alle 5 angenommen, 4500 B gespeichert**.
- **Ursache:** `Workspace.add_upload` berechnet den freien Platz einmal vor dem Kopieren und reserviert nichts.
- **Behebung (Vorschlag):** Platz unter dem Sperrobjekt reservieren (laufende Uploads mitzählen), nach Abbruch freigeben.

### S4 – Warteschlange und Auftragsliste unbegrenzt (mittel)
- **Messung:** 20.000 wartende Aufträge wurden in 0,3 s angenommen; `GET /api/jobs` lieferte danach **6,2 MB**, die die Seite jede Sekunde abfragt. Aufträge bleiben bis zum Serverende im Speicher.
- **Behebung (Vorschlag):** höchstens etwa 20 wartende Aufträge (sonst Meldung), fertige Aufträge nach Anzahl oder Zeit entfernen.

### S5 – Steuerzeichen im gespeicherten Dateinamen (mittel)
- **Messung:** Ein Video mit dem Namen `a<ESC>]0;PWNED-TITLE<BEL><ESC>[31mred<ESC>[0m.txt` wurde von `vidstore decode video.mp4` (ohne OUTPUT) decodiert. Die Ausgabe `Restored: …` enthält die rohen Steuerzeichen (Terminaltitel und Farbe werden gesetzt), und die Datei wurde mit diesem Namen angelegt.
- **Ursache:** `_check_info` verbietet nur `/`, `\` und NUL.
- **Behebung (Vorschlag):** Steuerzeichen (U+0000–U+001F, U+007F–U+009F) in Namen beim Encode und Decode ablehnen; Namen in Meldungen als `repr` ausgeben.

### S6 – CLI: Traceback bei Betriebssystemfehlern (niedrig)
- **Messung:** `vidstore decode v.mp4 ro/out.bin` in einem schreibgeschützten Ordner: Exit 1, **63 Zeilen** Ausgabe mit Traceback (Pfade, Quellzeilen), keine Variablenwerte in der Ausgabe gefunden. Eine unlesbare Eingabedatei lehnt Typer sauber ab (Exit 2).
- **Ursache:** `_handled` (`cli/app.py`) fängt nur `VidstoreError`; `PermissionError`, voller Datenträger und zu lange Namen laufen durch.
- **Einstufung:** im Chat zuerst „mittel“ genannt, hier auf „niedrig“ herabgestuft, weil nur Pfade und Quelltext sichtbar sind.
- **Behebung (Vorschlag):** `OSError` zusätzlich abfangen (`Error: …`, Exit 1), `pretty_exceptions_enable=False`.

### S7 – Aufträge nicht abbrechbar (niedrig)
- Ein laufender Auftrag kann nicht beendet werden, es gibt kein Zeitlimit; ein langer oder manipulierter Auftrag blockiert die Warteschlange bis zum Serverende. Die Rechenzeit wächst mit der Bildzahl (1 MB mit `bw-hd` ≈ 17 s). Die Zeit für manipulierte Videos mit sehr vielen Bildern wurde nicht gemessen.
- **Behebung (Vorschlag):** Abbruchzeichen im Fortschritts-Rückruf prüfen, Knopf „Cancel“ auf der Seite, optional Zeitlimit.

## Geprüft und in Ordnung
- **Pfadzugriff:** `/static/../server.py`, `/static/%2e%2e/server.py`, `/static/..%2fserver.py`, `/static/fonts/../../server.py` → alle **404**. Dateien liegen unter zufälliger ID, Namen sind nur Daten (Spec 09); ungültige IDs → 404.
- **Upload ohne `Content-Length`:** 5 MB in Stücken bei Grenze 1000 B → **413**, nichts bleibt liegen. Sehr lange Dateinamen: bis 1000 Zeichen angenommen, ab etwa 20.000 sauber als „Invalid multipart data“ (400) abgelehnt.
- **Seite:** keine Stellen mit `innerHTML`, `eval`, `document.write`; Nutzerdaten werden nur als Text eingesetzt.
- **Fehlerantworten:** immer `{"error": …}`, 500 ohne Details; API-Dokumentation (`/docs`) ist abgeschaltet.
- **Container:** läuft ohne Root, enthält keine Quellen und kein `uv`; Compose bindet nur `127.0.0.1`, entfernt alle Capabilities.
- **Abhängigkeiten:** `pip-audit` gegen die exportierte `uv.lock` (ohne Entwicklungspakete): **keine bekannten Schwachstellen**. `bandit` (mittel und höher): keine Funde.
- **Zugangsdaten:** keine Funde im Git-Verlauf (Suche nach `FFX` und `glpat` über alle Zweige, Volltextsuche über die 50 neuesten Stände); `authors.local.md` und `.env` sind nicht versioniert.
- **Fehlerbehandlung beim Schreiben:** `.part`-Dateien werden bei jedem Fehler entfernt, ein altes Ziel bleibt erhalten (Spec 06, Tests vorhanden).

## Nicht geprüft
- Speicherbedarf bei manipulierten Videos mit **sehr großen Bildern**, und PyAV/ffmpeg selbst als Angriffsfläche (C-Bibliothek verarbeitet fremde Videos; Schutz nur über Aktualisierung in `uv.lock`).
- Dekodierzeit bei sehr vielen manipulierten Bildern (Reed-Solomon in reinem Python, etwa 0,1 s je Bild).
- `pip-licenses` und `gitleaks` (laut Architektur für Woche 8 geplant), die CI-Konfiguration und der Runner.
- Bekannte Risiken aus früheren Schritten: Kaniko ist archiviert (keine Sicherheitsupdates); Starlette empfiehlt `httpx2` für den TestClient, Herkunft nicht geprüft (siehe `CLAUDE.md`).

## Empfohlene Reihenfolge (Vorschlag des Agenten, das Team entscheidet)
1. **S1** (Absturz durch fremde Datei, kleine Änderung im Decoder).
2. **S5, S6, S3** (kleine, unabhängige Änderungen: Steuerzeichen im Namen, CLI-Fehler, Upload-Grenze).
3. **S2, S4, S7** (Grenzen für Ergebnisse und Warteschlange, Abbruch von Aufträgen; zusammen planen).

Jede Behebung folgt dem üblichen Ablauf: Spec, Tests (der Befund wird zum Regressionstest), Code, `just check`, Mutationsprobe.
- **Umsetzung (Spec 11, S1):** `_Missing` in `codec/stream.py` zählt und merkt sich nur die ersten 10 Indizes; Meldungen unverändert. Die vorgeschlagene Zusatzregel (Index über der Bildzahl ablehnen) wurde **nicht** umgesetzt: Zählen genügt und die Regel könnte echte Videos mit langer Lücke mit anderer Meldung ablehnen. Nachmessung: behauptete Größe 10¹⁵ Byte ohne Daten → Fehler nach 4 ms, Spitzenspeicher 1,8 MB; ein Bild mit Index 4.294.967.295 → 5 ms, 1,8 MB. Regressionstests: `tests/codec/test_stream_limits.py`.
- **Umsetzung (Spec 11, S5):** `is_unsafe_name_char` in `domain/records.py` lehnt Steuerzeichen (C0, DEL, C1), Zeilen-/Absatztrenner und die neun Richtungsumschalter in Namen ab (Encode: `InvalidParameterError`, Decode: `StreamError`, Meldung zeigt den Namen maskiert). In der Weboberfläche ersetzt `base_name` solche Zeichen im gespeicherten Namen durch `_`. Erlaubt bleiben Umlaute, Emoji, CJK, geschütztes Leerzeichen und Zero-Width-Joiner. Bei der Prüfung durch den zweiten Agenten kam ein weiterer Absturz zutage: Ungültiges UTF-8 im Namen löste in `unpack_meta` einen `UnicodeDecodeError` statt eines `StreamError` aus (Traceback in der CLI, „internal error“ im Web-Auftrag); ebenfalls behoben. Regressionstests: `tests/domain/test_name_safety.py`, `tests/codec/test_stream_names.py`, `tests/web/test_name_sanitising.py`; zusätzlich `tests/test_source_hygiene.py` gegen unsichtbare Zeichen im Quelltext.
- **Umsetzung (Spec 11, S6):** `_handled` in `cli/app.py` fängt zusätzlich `OSError` und gibt `Error: <Grund>: <Pfad>` aus (Exit 1, Pfad mit maskierten Steuerzeichen); bei Fehlern mit zwei Pfaden (umbenennen/ersetzen) erscheinen beide (`Quelle -> Ziel`). `serve` prüft die Adresse vor dem Start selbst (`_check_address` in `web/server.py`), weil uvicorn einen belegten Port nur im Log meldet und sich mit Code 3 beendet: belegter Port → `Error: Address already in use`, ungültiger Host → eine `Error:`-Zeile, Exit 1, ohne Banner. Programmfehler (kein `OSError`) bleiben sichtbar. Regressionstests: `tests/cli/test_cli_os_errors.py`, `tests/cli/test_cli_serve_address.py` (mit einem Port, an dem wirklich etwas lauscht). **Nicht behandelt (niedrig, vom Prüf-Agenten genannt):** `BrokenPipeError` bei `… | head` (Meldung plus Python-Hinweis beim Schließen von stdout), `presets` und `--version` laufen ohne Umhüllung, und bei `decode` in einen Nicht-Ordner nennt die Meldung den versteckten Teildateinamen statt des Zielpfads.
- **Umsetzung (Spec 11, S3):** `Workspace._reserve` zählt jedes Stück unter dem Sperrobjekt, bevor es geschrieben wird (gespeicherte Uploads + laufende Uploads + Stück gegen `max_total_bytes`); beim Abschluss wechseln die Bytes in einem Schritt von „läuft“ zu „gespeichert“, bei Abbruch oder Fehler werden sie freigegeben. 5 parallele Uploads à 900 B bei 1500 B: jetzt 1 angenommen (vorher 5). Meldungen und Grenzen unverändert. Regressionstests: `tests/web/test_workspace_parallel.py`. **Nicht behandelt (vom Prüf-Agenten genannt):** Starlette legt den Anfragetext vor unserem Code in einer temporären Datei außerhalb des Arbeitsordners ab; der Platz dort wird nur durch die `Content-Length`-Prüfung begrenzt (Uploads ohne `Content-Length` umgehen sie) – gehört zu S2.
- **Umsetzung (Spec 11, S2):** neue Grenze für alle Dateien im Arbeitsordner (`--max-disk-mb`, Standard 8192) und mindestens 256 MB freier Datenträger. `Workspace.check_room()` summiert alle Dateien (auch Teildateien laufender Aufträge); es wird während Encode und Decode höchstens alle 0,25 s und noch einmal vor dem Anlegen des Ergebnisses aufgerufen, ein Überschreiten beendet den Auftrag mit „workspace is full“ und räumt auf. Uploads zählen gegen dieselbe Grenze. Uploads ohne `Content-Length` werden mit 411 abgelehnt und angekündigte Übergrößen noch vor dem Lesen des Inhalts mit 413 (reine ASGI-Middleware), womit auch der Zwischenspeicher des Frameworks pro Anfrage begrenzt ist. Regressionstests: `tests/web/test_workspace_disk.py`, `tests/web/test_disk_limit_api.py`, `tests/web/test_serve_disk.py`. **Nicht behandelt (niedrig, vom Prüf-Agenten genannt):** Der Zwischenspeicher des Frameworks (Systemordner) wächst bei n parallelen Uploads auf bis zu n × Upload-Grenze; die angekündigte Länge je Anfrage ist begrenzt, die Summe nicht. Die Middleware prüft den reinen Pfad und ignoriert ein Pfadpräfix hinter einem Proxy (nur lokale Nutzung).
- **Umsetzung (Spec 11, S4):** `JobRunner(max_queued=20, max_finished=50)`: der 21. wartende Auftrag wird mit `QueueFullError` (HTTP 429, Meldung „too many waiting jobs (20); wait until some have finished“) abgelehnt; nach jedem Auftragsende werden die ältesten fertigen Aufträge über 50 hinaus entfernt (wartende und laufende nie). Ein entfernter Auftrag liefert 404, die Auftragsliste bleibt begrenzt. Regressionstests: `tests/web/test_jobs_limits.py`.
- **Umsetzung (Spec 11, S7):** Aufträge lassen sich abbrechen: wartende sofort, laufende beim nächsten Fortschrittsaufruf (höchstens ein Bild später; der erste Hash-Durchlauf von `encode` meldet keinen Fortschritt). Die Ausnahme läuft durch Transcoder und Web-Schicht, Teildateien werden wie bei jedem Fehler entfernt; Status `cancelled`, Knopf „Cancel“ auf der Seite, `POST /api/jobs/{id}/cancel` (404 unbekannt, 409 beendet). Ein Zeitlimit wurde bewusst nicht eingeführt (Abbrechen von Hand reicht für lokale Nutzung). Regressionstests: `tests/web/test_jobs_cancel.py`.
