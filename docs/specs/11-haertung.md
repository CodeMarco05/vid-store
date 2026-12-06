# Spec 11 – Härtung nach der Sicherheitsanalyse (S1–S7)

**Status: ENTWURF, wird Befund für Befund umgesetzt (siehe Statuszeile je Abschnitt), nicht freigegeben.** Vom Agenten (Claude) entworfen auf Marcos Auftrag, die Befunde aus `docs/sicherheit.md` der Reihe nach zu beheben und jeden Schritt von einem zweiten Agenten prüfen zu lassen. Mit **(A)** markierte Punkte hat der Agent entschieden; Team bestätigt noch. Jeder Befund wird zu mindestens einem Regressionstest.

## Bezug
Backlog: Story 13 · Befunde, Messungen, Ursachen: [`sicherheit.md`](../sicherheit.md) · Komponenten: `codec/stream.py`, `domain/records.py`, `cli/app.py`, `web/workspace.py`, `web/jobs.py`, `web/server.py`, `web/static/`.
Reihenfolge der Umsetzung (A): S1, S5, S6, S3, S2, S4, S7.

## Story
Als Nutzer will ich, dass fremde Dateien (manipulierte Videos, große oder viele Uploads) das Programm weder abstürzen lassen noch den Datenträger füllen, und dass Fehler der Umgebung als kurze Meldung erscheinen.

---

## S1 – Decoder zählt fehlende Bilder statt sie aufzulisten
**Status: umgesetzt (2026-12-05).** Handmessung nach der Behebung: behauptete Größe 10¹⁵ Byte ohne Daten → `StreamError` nach 4 ms, Spitzenspeicher 1,8 MB (vorher: über 5 Minuten ohne Ende); ein Bild mit Index 4.294.967.295 → 5 ms, 1,8 MB.
- **Regel:** Der Decoder speichert nie eine Liste aller fehlenden Datenbilder, sondern die **Anzahl** und die **ersten 10 Indizes**. Speicher und Zeit hängen damit nur von der Zahl der gelesenen Bilder ab, nicht von der im Video behaupteten Größe oder einem hohen Index.
- **Meldungen bleiben unverändert** (`missing data frames: 5, 6, ..., 14, ... (15 of 20)`).
- **Entscheidung (A):** Die im Befund vorgeschlagene zusätzliche Regel „DATA-Index über der Zahl der gelesenen Bilder ablehnen“ wird **nicht** umgesetzt: Zählen reicht, und die Regel könnte echte Videos mit einer langen Lücke mit einer anderen Meldung ablehnen.
- **Akzeptanzkriterien**
  1. Behauptet das META eine Größe von 3.000.000 Datenbildern und endet das Video danach, dann gibt es `StreamError` mit den ersten 10 Indizes und `(3000000 of 3000000)`; Spitzenspeicher unter 20 MB, unter 3 s.
  2. Ein einzelnes DATA-Bild mit Index 2.000.000 (behauptete Größe darüber) führt zur gleichen Art Meldung, wieder unter 20 MB und 3 s.
  3. Lücken in der Mitte und am Ende werden zusammengezählt, die ersten 10 Indizes stammen aus beiden Stellen; genau 10 fehlende Bilder → ohne `...`, 11 → mit `...`.
  4. Nach einer Lücke werden keine Daten mehr in `sink` geschrieben (Verhalten unverändert).
  5. Alle bisherigen Tests (Meldungen, Round-Trips) bleiben unverändert grün.
- Einmalige Handmessung nach der Behebung (nicht als Test, weil ein Rückfall den Rechner lahmlegen würde): behauptete Größe 10¹⁵ Byte und Index 4.294.967.295.

## S5 – Steuerzeichen im gespeicherten Dateinamen
**Status: umgesetzt (2026-12-05).** Bei der Umsetzung ergänzt (A): `tests/test_source_hygiene.py` prüft, dass keine Quelldatei unsichtbare oder richtungsändernde Zeichen enthält (beim Schreiben der Tests waren solche Zeichen versehentlich in drei Testdateien gelandet). Ein bestehender Test wurde bewusst angepasst, weil sich die Regel ändert: der Namensgenerator in `test_meta_round_trip` schließt jetzt Steuerzeichen aus.
- **Regel:** Ein Dateiname im Video (META) und beim Encode darf keine Steuerzeichen enthalten: Unicode-Kategorie `Cc` (U+0000–U+001F, U+007F–U+009F), Zeilen-/Absatztrenner `Zl`/`Zp` (U+2028/2029) und die Richtungsumschalter U+202A–U+202E, U+2066–U+2069 (A). Andere Zeichen (Umlaute, Emoji, CJK, geschütztes Leerzeichen U+00A0) bleiben erlaubt.
- Encode: `InvalidParameterError`; Decode: `StreamError` (wie bei den anderen Namensregeln); Meldung zeigt den Namen als `repr` (maskiert).
- **Weboberfläche (A):** Beim Hochladen werden solche Zeichen im gespeicherten Namen durch `_` ersetzt (`base_name`), damit Dateien mit ungewöhnlichem Namen nicht unbrauchbar werden.
- **Akzeptanzkriterien**
  1. Namen mit ESC, BEL, TAB, Zeilenumbruch, DEL, U+0085, U+009F, U+2028, U+202E werden abgelehnt (Encode und Decode); `\x1f` abgelehnt, Leerzeichen `\x20` erlaubt; `~` und U+00A0 erlaubt; `\x7f` abgelehnt.
  2. Namen mit Umlauten, Emoji und CJK bleiben erlaubt (Round-Trip).
  3. Ein Video mit Steuerzeichen im Namen (von Hand gebaut) wird bei `decode` mit `StreamError` abgelehnt, nichts wird geschrieben, die Ausgabe enthält keine Steuerzeichen.
  4. Upload mit Name `a\x1b[31mb.txt` wird als `a_[31mb.txt` gespeichert und kann encodiert werden.
  5. Ein Name, der kein gültiger UTF-8-Text ist (rohes msgpack), ergibt `StreamError` statt `UnicodeDecodeError` (bei der Prüfung gefunden).

## S6 – CLI zeigt bei Betriebssystemfehlern keinen Traceback
**Status: umgesetzt (2026-12-05).** Typer zeigt Variablenwerte in Tracebacks standardmäßig schon nicht (Version 0.29); die Einstellung ist trotzdem ausdrücklich gesetzt und durch einen Test festgehalten.
- **Regel:** `_handled` fängt zusätzlich `OSError` (Rechte, voller Datenträger, Name zu lang, Ordner statt Datei) und gibt `Error: <Grund>: <Pfad>` aus, Exit-Code 1. Typer zeigt bei unerwarteten Fehlern keine Variablenwerte (`pretty_exceptions_show_locals=False`) (A). Echte Programmfehler (keine `OSError`) bleiben sichtbar.
- **Akzeptanzkriterien**
  1. `decode VIDEO ordner-ist-datei/aus.bin` (Elternteil ist eine Datei, wirkt auch als Root) → Exit 1, eine Zeile `Error: …`, kein `Traceback`.
  2. Ein Dienst, der `OSError(ENOSPC)` wirft, ergibt `Error: No space left on device`, Exit 1; gilt für `encode`, `decode`, `verify`.
  3. Ein anderer Fehler (`RuntimeError`) wird **nicht** verschluckt.
  4. Steuerzeichen in einem Pfad der Meldung werden maskiert ausgegeben (A).
  5. `serve` prüft die Adresse vor dem Start selbst (uvicorn meldet einen belegten Port nur im Log und beendet sich mit Code 3): belegter Port → `Error: Address already in use`, ungültiger Host → eine `Error:`-Zeile, jeweils Exit 1, ohne Banner und ohne uvicorn-Zeile (A). Getestet mit einem Port, an dem wirklich etwas lauscht.
  6. Nennt ein Fehler zwei Pfade (umbenennen/ersetzen), erscheinen beide: `Quelle -> Ziel`; auch der Grundtext wird maskiert (A).

## S3 – Upload-Gesamtgrenze bei parallelen Uploads
**Status: umgesetzt (2026-12-05).**
- **Regel:** Der Workspace zählt die Bytes laufender Uploads unter dem Sperrobjekt mit (je Stück vor dem Schreiben prüfen, bei Abbruch freigeben). Hochgeladene + laufende Bytes überschreiten `max_total_bytes` nie.
- **Akzeptanzkriterien**
  1. 5 parallele Uploads à 900 B bei Grenze 1500 B → genau 1 angenommen, 4 mit `TooLargeError`; gespeicherte Summe ≤ 1500 B.
  2. Ein abgebrochener oder abgelehnter Upload gibt seine Bytes frei (danach passt ein kleiner Upload wieder).
  3. Einzelgrenze und bisheriges Verhalten bleiben (Tests aus `test_workspace.py` unverändert grün).

## S2 – Ergebnisse und Datenträger begrenzen
**Status: umgesetzt (2026-12-05).** Bei der Umsetzung festgelegt (A): (1) Zusätzlich zur Prüfung während des Auftrags wird **vor dem Anlegen des Ergebnisses** noch einmal geprüft (der Encoder schreibt die Datei erst beim Abschluss aus dem Zwischenspeicher). (2) Uploads ohne `Content-Length` werden mit 411 abgelehnt, und die Größenprüfung der angekündigten Länge läuft jetzt in einer reinen ASGI-Middleware **vor** dem Lesen des Inhalts (die bisherige Prüfung im Handler lief erst nach dem Zwischenspeichern durch das Framework). (3) `serve` lehnt eine Gesamtgrenze unter der Upload-Grenze ab; `/api/presets` nennt `max_disk_bytes` und `min_free_bytes`. (4) Ein bestehender Test wurde angepasst, weil sich die Schnittstelle ändert: `test_cli_serve_passes_the_options` erwartet jetzt auch `max_disk_mb`.
- **Regel:** Neue Grenze für **alle** Dateien im Arbeitsordner (Uploads + Ergebnisse + laufende `.part`-Dateien): `max_disk_bytes` (`--max-disk-mb`, Standard 8192) (A). Außerdem müssen mindestens 256 MB auf dem Datenträger frei bleiben (A). Während eines Auftrags wird beides höchstens alle 0,25 s geprüft (im Fortschritts-Rückruf); wird eine Grenze überschritten, endet der Auftrag mit `TooLargeError`, die Teildatei wird entfernt. Uploads zählen ebenfalls gegen `max_disk_bytes`.
- Hinweis aus dem Review von S3 (A): Starlette legt den Anfragetext vorab in einer temporären Datei außerhalb des Arbeitsordners ab; bei Uploads ohne `Content-Length` greift die frühe Größenprüfung nicht. Bei der Umsetzung prüfen, ob ein Upload ohne `Content-Length` abgelehnt werden soll (HTTP 411).
- Ohne Angabe (`None`, nur Tests/Programmaufruf) gilt keine Gesamtgrenze, damit vorhandene Aufrufe unverändert bleiben.
- **Akzeptanzkriterien**
  1. Ein Auftrag, dessen Ergebnis die Grenze überschreitet, endet als `failed` mit „workspace is full“; kein `.part`, kein Ergebnis im Ordner; Quelldatei unverändert.
  2. Ein Auftrag unter der Grenze läuft wie bisher (Round-Trip).
  3. Weniger freier Platz als verlangt → Auftrag und Upload mit klarer Meldung (Test mit ersetztem `disk_usage`).
  4. Upload, der `max_disk_bytes` überschreiten würde → 413.
  5. `vidstore serve --help` zeigt `--max-disk-mb` mit Standard 8192; ungültige Werte (0) werden abgelehnt.

## S4 – Warteschlange und Auftragsliste begrenzen
**Status: umgesetzt (2026-12-05).** Bei der Umsetzung ergänzt: `JobRunner.list()` kopiert die Aufträge jetzt in einem gesperrten Schritt (vorher schlug es jede ID nach dem Entsperren nach und hätte mit dem Entfernen alter Aufträge gewettlaufen).
- **Regel:** Höchstens 20 **wartende** Aufträge (A); der 21. wird mit `429` und Meldung abgelehnt (`QueueFullError`). Von den **fertigen** Aufträgen (`done`/`failed`/`cancelled`) bleiben die letzten 50 in der Liste (A); wartende und laufende werden nie entfernt.
- **Akzeptanzkriterien**
  1. Bei laufendem Auftrag werden genau 20 weitere angenommen, der nächste abgelehnt; nach Ende eines Auftrags geht es wieder.
  2. Nach 60 fertigen Aufträgen listet `GET /api/jobs` 50 (die neuesten); ein entfernter Auftrag → 404.
  3. API: Ablehnung → HTTP 429, `{"error": …}`.

## S7 – Aufträge abbrechbar
**Status: umgesetzt (2026-12-05).** Umsetzung: neuer Status `cancelled` (zählt als fertig für S4), `JobRunner.cancel`, Abbruch laufender Aufträge über eine Ausnahme im Fortschrittsaufruf (`JobCancelledError`), die Transcoder und Web-Schicht wie jeden Fehler aufräumen; `POST /api/jobs/{id}/cancel` und ein Knopf „Cancel“ auf der Seite. Ein laufender Auftrag ohne weiteren Fortschrittsaufruf läuft bis zum Ende (dokumentiert und getestet).
- **Regel:** Wartende Aufträge werden sofort `cancelled`, laufende beim nächsten Fortschrittsaufruf (also nach höchstens einem Bild; der erste Hash-Durchlauf von `encode` meldet keinen Fortschritt, dort kann es länger dauern). Teildateien werden entfernt wie bei jedem Fehler. `POST /api/jobs/{id}/cancel` → 200 mit dem Auftrag; unbekannt → 404; schon beendet → 409. Die Seite bekommt einen Knopf „Cancel“ bei wartenden und laufenden Aufträgen. Ein Zeitlimit wird **nicht** eingeführt (A): Abbrechen von Hand reicht für lokale Nutzung.
- **Akzeptanzkriterien**
  1. Wartender Auftrag → `cancelled`, seine Arbeit läuft nie.
  2. Laufender echter `encode` wird abgebrochen: Status `cancelled`, im Arbeitsordner bleibt nur die Quelldatei; der nächste Auftrag läuft danach.
  3. Beenden eines schon fertigen Auftrags → 409; unbekannte ID → 404.
  4. Abgebrochene Aufträge zählen als fertig für die Begrenzung aus S4.

---

## Nicht im Scope
Zugriff durch fremde Webseiten (Host/Origin/CORS), Sicherheits-Header, Anmeldung und `--host`-Warnung (Teamentscheidung, siehe `sicherheit.md`), Zeitlimit für Aufträge, Prozess-Isolation der Aufträge.

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
