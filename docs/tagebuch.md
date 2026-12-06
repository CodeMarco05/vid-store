# Projekttagebuch – vidstore

**Team:** Marco Brandt, Carlo Derouaux

Regeln: 2–3 Einträge pro Woche, laufend geschrieben, nie nachträglich geglättet. Jeder Eintrag nennt den Autor.
Architekturentscheidungen stehen zusätzlich im Entscheidungsprotokoll (`docs/architektur.md`).
Ausführliches Prompt-/Ablaufprotokoll: `project-course/`.

## Eintragsvorlage
### <Datum> – <Kurztitel>
- **Autor:** <Name>
- **Story / Commit / MR:** <…>
- **An den Agenten gegeben:** Aufgabe, Spec, Kontextdateien/Instruktionen, Modus (Completion/Chat/Agent), Modell; Prompt gekürzt oder verlinkt
- **Ergebnis:** was funktionierte / was nicht
- **Entscheidung:** übernommen / angepasst / abgelehnt – warum, und wie bemerkt (Test, Review, Code lesen)
- **Nächstes Mal:** (optional)

---

## Woche 4

### 2026-11-13 – Chunking und Frame-Nachricht
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 1, Spec 01; Commit `36b8708` ("feat(domain): Chunking und Frame-Nachricht")
- **An den Agenten gegeben:** Auftrag "Chunking und Kodierung der Eingabe in speicherbare Binärdaten, eigenständig und austauschbar". Kontext: Briefing und Architektur; Modus Agent, Claude Sonnet 5.5. Ausführlich: `project-course/entries/006-chunking-und-framing.md`.
- **Ergebnis:** Spec-Entwurf, 50 Tests, `chunking.py` (Protokoll `Chunker`), `header.py` (14-Byte-Header, CRC32, Sync-Byte). Alles grün. Mutationsprobe mit gezielt eingebauten Fehlern: Tests schlagen an.
- **Entscheidung:** übernommen, **aber** Code vor Freigabe der Spec entstanden (Abweichung vom Prozess, offen vermerkt). Fehler des Agenten: Die erste Mutationsprobe lief wegen `sed -i`-Syntax auf macOS gar nicht und sah wie "Tests fangen nichts" aus; bemerkt an der Fehlerausgabe, mit Python-Skript wiederholt.
- **Nächstes Mal:** Spec vor Code freigeben lassen; bei einer Mutationsprobe zuerst prüfen, dass die Änderung angewendet wurde.

### 2026-11-13 – Fehlerkorrektur: Entscheidung und Spec
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 2, Spec 02; Commit "docs: Spec 02 Fehlerkorrektur entwerfen"
- **An den Agenten gegeben:** "Fehlerkorrektur einbauen, du darfst wählen, melde zuerst zurück". Modus Agent, Claude Sonnet 5.5. Siehe `project-course/entries/007-fehlerkorrektur-entscheidung.md`.
- **Ergebnis:** Agent wählt Reed-Solomon (`reedsolo`, verschränkt) und verwirft Hamming, BCH, LDPC, reine Wiederholung, Fountain-Codes, Eigenbau; kurze Prüfung der Bibliothek (16 Fehler korrigiert, 17 scheitern laut).
- **Entscheidung:** als Entwurf übernommen; Team bestätigt noch. Es ist bisher **keine** Entscheidung gegen den Agenten (wird hier ehrlich nicht behauptet).
- **Nächstes Mal:** Alternativen im Team gegenlesen, mindestens einen Parameter (z. B. `nsym`, CRC-Umfang) bewusst anders entscheiden, wenn es dafür einen Grund gibt.

### 2026-11-13 – Fehlerkorrektur: Umsetzung
- **Autor:** Carlo Derouaux
- **Story / Commit / MR:** Story 2, Spec 02; Commit "feat(domain): Fehlerkorrektur mit Reed-Solomon"
- **An den Agenten gegeben:** "Code für die Fehlerkorrektur implementieren und mit Tests abdecken, iterieren oder melden". Modus Agent, Claude Sonnet 5.5. Siehe `project-course/entries/008-fehlerkorrektur-umsetzung.md`.
- **Ergebnis:** `fec.py` (`ErrorCorrector`, `ReedSolomonCorrector`), 44 Tests, gesamt 102 grün. Sieben eingebaute Fehler wurden alle von Tests gefunden.
- **Entscheidung:** übernommen. Gemerkt durch: Tests zuerst rot (Modul fehlte), dann grün; Mutationsprobe. Grenze: Schaden wird nur durch Byte-Flips simuliert, nicht durch echte Videokompression (Story 6).
- **Nächstes Mal:** Laufzeit bei großen Frames messen, sobald der Codec da ist.

### 2026-11-13 – GitLab-CI: Tests bei jedem Push
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 0 (Pipeline); Commit `4e65291`. Eintrag: `project-course/entries/009-gitlab-ci.md`
- **An den Agenten gegeben:** "Einen GitLab-Runner implementieren, der bei jedem Push die Tests ausführt" plus Screenshot der Runner-Liste. Modus Agent, Claude Sonnet 5.5.
- **Ergebnis:** `.gitlab-ci.yml` (Stufen `lint`, `test`, JUnit-Bericht, Docker-Runner mit Tag `build`), Rezept `just test-ci`. Die Befehle wurden in einer sauberen Kopie des letzten Commits mit frisch installiertem `uv`/`just` geprüft (102 Tests grün). Ein Lauf auf dem Server ist noch nicht erfolgt.
- **Entscheidung:** übernommen; Docker- statt Shell-Runner begründet (siehe Entscheidungsprotokoll). Grenze: Die Server-Prüfung der Datei ging nicht (Token ohne API-Recht), also ist erst der erste Push der Beweis.
- **Nächstes Mal:** Ersten Pipeline-Lauf auswerten; langsame Tests (ffmpeg) in CI entscheiden.

### 2026-11-13 – CLI mit Befehlen, Optionen und Hilfe
- **Autor:** Carlo Derouaux
- **Story / Commit / MR:** Story 5 (und Teile von 4 und 7), Spec 03; Commit `08b0bc5`. Eintrag: `project-course/entries/010-cli.md`
- **An den Agenten gegeben:** "CLI mit korrekten Endpunkten und Hilfe für die normale Umwandlung implementieren". Modus Agent; Modellwechsel während des Schritts von Claude Sonnet 5.5 zu Claude Opus 5.5.
- **Ergebnis:** `encode`, `decode`, `verify`, `info`, `presets`, `--version` mit Hilfe, Wertebereichen und Beispielen; Profile/Presets und Kapazitätsrechnung in der Domain; Ausgabeschutz (auch Symlink/`..`); 95 neue Tests, gesamt 197 grün; Mutationsprobe mit 10 eingebauten Fehlern: alle gefunden. Die eigentliche Umwandlung fehlt noch, die CLI sagt das offen ("not implemented yet").
- **Entscheidung:** übernommen. Fehler des Agenten: Beim Umbenennen von Parametern per Textersatz wurde aus `profile.` ein `prosource.`; ruff fand eine Stelle, ein `diff` gegen die Sicherung zwei weitere in Ausgabetexten, die kein Test abdeckte. Zurück auf die Sicherung, Test ergänzt, Regel in `AGENTS.md`/`CLAUDE.md` aufgenommen.
- **Nächstes Mal:** Raster/Codec (Story 3), damit `encode` wirklich arbeitet; Presets nach Messung festlegen.

### 2026-11-13 – Raster: Bytes ↔ Pixelzellen
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 3, Spec 04; Commit `c564531`. Eintrag: `project-course/entries/011-raster.md`
- **An den Agenten gegeben:** Erst Plan für den nächsten Teil anfordern, dann Go mit der Vorgabe "kleine Teile, keine großen Änderungen, einzeln testbare Subsysteme". Modus Agent, Claude Opus 5.5.
- **Ergebnis:** Nur das Raster (`codec/grid.py`, numpy, kein Video) mit Spec 04 und 34 Tests; gesamt 231 grün.
- **Entscheidung:** übernommen. Die Mutationsprobe fand zwei Lücken in den Tests (ganze Zelle statt Zellmitte mitteln, Schwelle 64 statt 128 blieben unbemerkt). Neue Tests: zerstörte Zellkanten, Kontrastverlust. Dabei aufgefallen: 2 Bit (Graustufen) ist bei Kontrastverlust nicht robust; als Grenze dokumentiert und mit Test festgehalten statt versteckt. Zweiter Befund: veralteter Python-Bytecode täuschte nach einer Mutation Fehler im Originalcode vor; Ursache gefunden, Regel ergänzt.
- **Nächstes Mal:** Teilschritt 2 (Strom: BOOT/META/DATA) erst nach Go.

### 2026-11-13 – Strom: BOOT, META, DATA
- **Autor:** Carlo Derouaux
- **Story / Commit / MR:** Stories 0, 3, 4, 7; Spec 05; Commit `a6edb3b`, `4ab8c18`, `87b458f`. Einträge: `project-course/entries/012-strom-spec.md`, `013-strom-umsetzung.md`
- **An den Agenten gegeben:** Zuerst einen vom Agenten selbst vorgeschlagenen Prompt (Spec zuerst, nach der Spec anhalten), dann "Strom bauen, testen, iterieren, bei Unklarheiten fragen". Modus Agent, Claude Opus 5.5.
- **Ergebnis:** Spec 05 mit acht markierten Agent-Entscheidungen (E1–E8) und Alternativen; `domain/records.py` und `codec/stream.py` mit 110 neuen Tests, gesamt 341 grün. Mutationsprobe: 2 von 17 eingebauten Fehlern blieben zunächst unbemerkt (zu kleine BOOT-Bilder, verlorenes META-Bild), zwei Tests ergänzt.
- **Entscheidung:** übernommen; E1–E8 ohne Änderung. Gemerkt durch: Mutationsprobe, nicht durch die grünen Tests. Grenze: nur synthetische Schäden, keine echte Kompression; Strom muss geordnet sein.
- **Nächstes Mal:** E1–E8 vor der Freigabe noch einmal bewusst prüfen; Video-Adapter (Teilschritt 3).

### 2026-11-13 – Video-Adapter und echte Umwandlung
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Stories 0, 4, 5, 7; Spec 06 (ändert Spec 03); Commit `54f5866`, `89568dd`, `7b71b25`. Eintrag: `project-course/entries/014-video-und-pipeline.md`
- **An den Agenten gegeben:** "Video-Adapter mit PyAV-Writer und -Reader, Encode und Decode, alles testbar". Zwischenfrage: lässt sich Encode/Decode parallelisieren? Modus Agent, Claude Opus 5.5.
- **Ergebnis:** `vidstore encode`/`decode`/`verify` funktionieren erstmals wirklich (H.264, CRF 18), bitgenau für 1, 2 und 3 Bit; `.part` + atomares Umbenennen, Selbstprüfung. 1 MB: ≈ 17 s Encode inkl. Prüfung, ≈ 7 s Decode.
- **Entscheidung:** übernommen. Ein alter CLI-Test ("not implemented yet") wurde bewusst ersetzt, weil sich die Spec geändert hat, nicht um grün zu werden. Gemerkt durch Mutationsprobe: Ort der Decode-Teildatei war ungetestet, und der erste neue Test dafür war selbst zu schwach. Parallelisierung nur beantwortet, nicht gebaut.
- **Nächstes Mal:** Story 6 (echte Neukodierung) vor jeder Beschleunigung; Spec 06 gemeinsam prüfen.

### 2026-11-13 – Trägerfilm: Format behalten statt umschreiben
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 10, Spec 07 (ändert Spec 05); Commit `6bc65df`, `4ce44d0`, `017f95a`. Eintrag: `project-course/entries/015-traegerfilm.md`
- **An den Agenten gegeben:** Auftrag "Umwandlung mit Trägerfilm" plus eine vollständige technische Formatbeschreibung (Pipeline, BOOT `VST1`, FEC, Trägermodus, Auflösungssuche, Presets). Modus Agent, Claude Opus 5.5.
- **Ergebnis:** Der Agent fragte zuerst nach, weil die Beschreibung in mehreren Punkten von unserem umgesetzten Format abweicht. Ich habe entschieden: nur den Trägerfilm auf unserem Format bauen, die Auflösungssuche später als eigenen Schritt. Danach `--carrier`/`--strength`, Zellpaare, Film als endlose Quelle; bitgenau über echtes mp4 für 1 und 3 Bit. Sichtprüfung: der Film bleibt erkennbar.
- **Entscheidung:** angepasst – bewusst **nicht** die ganze mitgegebene Beschreibung umgesetzt (Specs 01–05 bleiben stabil, Schritt bleibt prüfbar); Abweichungen in Spec 07 aufgelistet. Gemerkt durch: Rückfrage des Agenten vor dem Bauen. Mutationsprobe fand drei Testlücken (u. a. gegenläufige Artefakte an Zellkanten).
- **Nächstes Mal:** mit echtem Film und Plattform-Neukodierung prüfen (Story 6); Schachbrett-Rand im Trägermodus im Team besprechen.

### 2026-11-13 – Rückskalierung beim Decode
- **Autor:** Carlo Derouaux
- **Story / Commit / MR:** Story 8, Spec 08; Commit `3970c15`, `ef35fd3`. Eintrag: `project-course/entries/016-rueckskalierung.md`
- **An den Agenten gegeben:** die fehlende Funktion aus dem Vergleich mit der Referenz (Auflösungssuche in den ersten 3 Bildern, bilineares Zurückskalieren). Modus Agent, Claude Opus 5.5.
- **Ergebnis:** Videos, die eine Plattform verkleinert ausliefert, werden erkannt und zurückskaliert. Echter Test: `youtube`-mp4 auf 720p und 480p bei CRF 28 neu kodiert → bitgenau. Eigene numpy-Skalierung, kein neues Paket.
- **Entscheidung:** übernommen. Gemerkt durch: Laufzeit der Tests (4K wurde zuerst probiert → Reihenfolge „kleinste zuerst“) und Mutationsprobe (diese Reihenfolge war ungetestet). Grenze: Original muss eine Standardgröße sein.
- **Nächstes Mal:** Story 6 mit echtem Upload; Laufzeit der Suche bei fremden 4K-Videos messen.

### 2026-11-13 – justfile für Bedienung und Vorführung
- **Autor:** Carlo Derouaux
- **Story / Commit / MR:** Story 0/9 (Bedienung, Demo); Commit `20048bd`. Eintrag: `project-course/entries/017-justfile.md`
- **An den Agenten gegeben:** eine Beispiel-`justfile` als Vorlage ("ähnlich, darf einfacher sein"). Modus Agent, Claude Opus 5.5.
- **Ergebnis:** Befehle in vier Gruppen (Video, Trägerfilm, Vorführung, Entwicklung); `just showcase-all` erzeugt Beispieltext und -film, codiert sieben Varianten und prüft jede mit `cmp` (alle bitgenau, ca. 1,5 min). CI-Rezepte unverändert.
- **Entscheidung:** angepasst: Vorlage an unsere CLI angeglichen (`--color 3` statt `color`, `info` nur für Dateien, kein `build`, weil PyInstaller noch fehlt). Gemerkt durch: jedes Rezept einmal wirklich ausgeführt; dabei fiel ein Fehler im `fmt`-Rezept auf.
- **Nächstes Mal:** Vorführung für die Präsentation (Woche 9) mit einem echten Film proben.

### 2026-11-13 – Weboberfläche mit `just serve`
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 12, Spec 09; Commit `0b11de7`, `963d257`, `bfa48b1` (nachgetragen 2026-12-06). Eintrag: `project-course/entries/018-weboberflaeche.md`
- **An den Agenten gegeben:** Wunsch nach einer lokalen Weboberfläche mit temporärem Ordner; zuerst einen Plan verlangt, dann „genau so bauen“ mit Schreibmaschinenschrift und Farbgebung nach Vorbild einer Webseite. Modus Agent, Claude Opus 5.5.
- **Ergebnis:** `just serve` öffnet `localhost:3000`: Hochladen, Encode mit allen Optionen (auch Trägerfilm), Decode, Verify, Herunterladen; der Ordner verschwindet beim Beenden. 75 neue Tests, echter Lauf im Browser.
- **Entscheidung:** angepasst – Upload-Grenze auf 1 GB statt der vorgeschlagenen 500 MB, alle Eingabeoptionen in die Oberfläche, `--port` für `just serve`. Gemerkt durch: eigene Tests im Browser. Fehler des Agenten: Beim Stoppen des Testservers traf er einen Prozess meines Browsers statt des Servers.
- **Nächstes Mal:** Fortschritt/Restzeit für Aufträge; gemeinsam entscheiden, ob die Weboberfläche ins Produkt (und in die Präsentation) gehört.

### 2026-11-13 – Container, Compose und Image-Build in der Pipeline
- **Autor:** Carlo Derouaux
- **Story / Commit / MR:** Story 9, Spec 10; Commit `276c351`, `8b2b259` (nachgetragen 2026-12-06). Eintrag: `project-course/entries/020-container.md`
- **An den Agenten gegeben:** Dockerfile, Compose, manueller Build-Schritt in GitLab mit Commit-Hash als Tag; zusätzlich README-Anleitungen für lokal und Docker, jeweils lokal testen. Modus Agent, Claude Opus 5.5.
- **Ergebnis:** Image läuft lokal (Weboberfläche und CLI bitgenau, ohne Root, nur über `127.0.0.1`), manueller Job `build-image` lädt `registry…:<kurzer Hash>` hoch; Job-Skript lokal gegen eine Test-Registry mit Passwort geprüft. README in einer frischen Kopie Schritt für Schritt nachgespielt. Die Pipeline (Lint, Test) läuft auf dem Server grün.
- **Entscheidung:** angepasst – auf Rückfrage des Agenten: GitLab Container Registry statt eines externen Artifactory, kurzer Hash. Werkzeug Kaniko (archiviert) vom Agenten nach lokalen Tests gewählt, weil Buildah ohne Privilegien scheitert; Risiko notiert.
- **Nächstes Mal:** ersten Knopfdruck in GitLab auswerten (Registry an? Runner erlaubt Kaniko?).

### 2026-12-05 – Sicherheits- und Stabilitätsanalyse
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 13 (neu), `docs/sicherheit.md`; Commit `2c50601` (nachgetragen 2026-12-06). Eintrag: `project-course/entries/021-sicherheitsanalyse.md`
- **An den Agenten gegeben:** Das ganze Projekt auf Sicherheitsprobleme und Absturzstellen prüfen, danach die Ergebnisse wie die übrigen Schritte dokumentieren; später zwei Befunde streichen lassen. Modus Agent, Claude Sonnet 5.5.
- **Ergebnis:** Code aller Schichten gelesen und Verdachtsstellen mit kleinen Skripten nachgestellt: 7 Befunde (1 hoch, 4 mittel, 2 niedrig). Hoch: Ein manipuliertes Video kann den Decoder mit einer riesigen Liste fehlender Bilder zum Einfrieren oder Absturz bringen (40 Byte je behauptetem Bild gemessen). Mittel: Ergebnisse unbegrenzt (3× bis 10× der Eingabe), Upload-Grenze durch parallele Uploads umgehbar, Warteschlange unbegrenzt, Steuerzeichen im Dateinamen. In Ordnung: Pfadzugriff, Namen als Daten, keine HTML-Einfügestellen, `pip-audit` und `bandit` ohne Funde, keine Zugangsdaten im Verlauf.
- **Entscheidung:** **Gegen Befunde des Agenten entschieden:** Der Agent hatte zusätzlich gemeldet, dass die Weboberfläche weder `Host` noch `Origin` prüft und keine Sicherheits-Header setzt (als „hoch“ eingestuft), sowie dass `--host` ohne Warnung und ohne Anmeldung möglich ist. Beides habe ich als nicht relevant gestrichen, weil die Oberfläche nur über `localhost` läuft; es steht nicht mehr in der Analyse. Offen bleibt die Reihenfolge der Behebung (Vorschlag des Agenten: S1, dann die kleinen Punkte). Es wurde nichts am Produkt geändert. Fehler des Agenten: Die erste Messung behauptete eine Dateigröße von 10¹⁵ Byte und hing über 5 Minuten, derselbe Fehler steckte noch in der „korrigierten“ Fassung; erst die dritte Messung mit kleinen Größen lieferte Zahlen. Einen Befund (hoher Index in einem einzelnen Bild) nannte der Agent im Chat, als wäre er gemessen; er ist nur aus dem Code abgeleitet und so in der Doku gekennzeichnet.
- **Nächstes Mal:** S1 als Spec mit Regressionstest beheben; jeden Befund als Test festhalten, nicht nur als Skript.

### 2026-12-05 – Härtung der Sicherheitsbefunde, Schritt für Schritt
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 13, Spec 11; ein Commit je Befund: `782233f` (S1), `a2004c5` (S5), `ba5fb0d` (S6), `cb4b3e2` (S3), `0a2a39a` (S2), `1223eb5` (S4), `32da2db` (S7). Eintrag: `project-course/entries/022-haertung.md`
- **An den Agenten gegeben:** Die Befunde aus der Sicherheitsanalyse der Reihe nach beheben, jeden Schritt von einem zweiten Agenten prüfen lassen. Modus Agent, Claude Sonnet 5.5 plus ein Prüf-Agent je Schritt.
- **Ergebnis (laufend):** S1 behoben: Der Decoder zählt fehlende Bilder, statt sie aufzulisten. Eine behauptete Größe von 10¹⁵ Byte, die vorher über 5 Minuten hing, scheitert jetzt nach 4 ms mit 1,8 MB Speicher. S5 behoben: Steuerzeichen und Richtungsumschalter im gespeicherten Dateinamen werden abgelehnt (Web: durch `_` ersetzt); dabei fand der Test zu einem Hinweis des Prüf-Agenten einen echten Absturz (ungültiges UTF-8 im Namen). S6 behoben: Betriebssystemfehler (keine Rechte, Datenträger voll, Port belegt) erscheinen in der CLI als eine Zeile `Error: …` statt als 63 Zeilen Traceback. S3 behoben: Die Upload-Gesamtgrenze hält jetzt auch bei parallelen Uploads (vorher 5 × 900 B bei 1500 B Grenze angenommen). Der Prüf-Agent zeigte, dass meine Tests auch eine Prüfung erst am Ende bestanden hätten; ein Test mit gehaltenem Upload fängt das jetzt. S2 behoben: Eine Gesamtgrenze für alle Dateien (`--max-disk-mb`, Standard 8 GB) und mindestens 256 MB freier Platz stoppen Aufträge, die den Datenträger füllen würden (vorher unbegrenzt, Ergebnisse 3× bis 10× so groß wie die Eingabe); Uploads ohne `Content-Length` werden abgelehnt. S4 behoben: höchstens 20 wartende Aufträge (sonst 429) und nur die letzten 50 fertigen bleiben in der Liste (vorher 20.000 Aufträge in 0,3 s angenommen, Liste 6,2 MB). S7 behoben: Aufträge lassen sich abbrechen (wartende sofort, laufende beim nächsten Fortschritt), mit Knopf auf der Seite. Damit sind alle sieben Befunde der Analyse umgesetzt. Der Prüf-Agent fand eine Lücke: uvicorn meldet einen belegten Port nur selbst im Log und beendet sich mit Code 3, mein Test dafür war wirkungslos; `serve` prüft die Adresse jetzt selbst.
- **Entscheidung:** Bei S1 bewusst vom Vorschlag der Analyse abgewichen: Die Zusatzregel „DATA-Index über der Bildzahl ablehnen“ entfällt, weil Zählen genügt und die Regel echte Videos mit langer Lücke abweisen könnte.
- **Nächstes Mal:** Specs 01–11 gemeinsam freigeben; ersten Lauf der Pipeline mit den Härtungen und den Image-Build in GitLab auswerten; die niedrigen Restpunkte aus `docs/sicherheit.md` bewerten. Fehler des Agenten bisher: zuerst auf `main` statt `dev` committet (vor dem Push bemerkt); unsichtbare Richtungszeichen versehentlich in drei Testdateien geschrieben (gefunden, bereinigt, mit einem Test abgesichert).

### 2026-12-06 – Versuch: Rendern und Lesen parallel
- **Autor:** Marco Brandt
- **Story / Commit / MR:** Story 11 (nur gemessen, kein Produktcode); Commit `b4f315f`; Eintrag: `project-course/entries/023-paralleles-rendern.md`
- **An den Agenten gegeben:** Ausprobieren, ob paralleles Rendern das Umwandeln schneller macht, nur testen und berichten, Versuch und Ergebnisse in den Markdown-Dateien festhalten. Modus Agent, Claude Sonnet 5.5.
- **Ergebnis:** Erst die Zeit je Stufe gemessen (Decode: 54 % Reed-Solomon, 41 % Zellen lesen; Encode: je rund ein Viertel Reed-Solomon und Zeichnen, knapp die Hälfte x264). Dann vier Prototypen mit Prozess-Pool: Encode bis 1,5×, Decode bis 2,4×, Standard-`encode` mit Selbstprüfung 17,5 s → 10,1 s (1,7×). Die parallel erzeugten Videos sind byte-identisch zum seriellen.
- **Entscheidung:** nicht übernommen, das Team entscheidet. Grenzen: nur eine Maschine, ein Preset, ein Lauf je Zahl; der Pool müsste bei Abbruch und Plattengrenze sauber enden. Fehler des Agenten: Ein Messskript über stdin gestartet, die Prozesse konnten es unter macOS nicht neu laden (aus Datei wiederholt).
- **Nächstes Mal:** Entscheiden, ob die 1,7× die zusätzliche Komplexität wert sind; sonst zuerst die billigeren, ungetesteten Ideen messen (kompiliertes Reed-Solomon, Hochskalieren durch PyAV).
