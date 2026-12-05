# Spec 09 – Weboberfläche (`just serve`)

**Status: ENTWURF, umgesetzt, nicht freigegeben.** Vom Agenten (Claude) für Marco Brandt geplant; Marco hat den Plan freigegeben („genau so bauen“) und die Empfehlungen übernommen: FastAPI, 2 GB gesamt, ein Auftrag gleichzeitig, `service/`-Umbau zuerst; Grenze je Datei auf Marcos Wunsch **1 GB** (statt 500 MB). Weiter: Gestaltung nach Marcos Vorgabe: Schreibmaschinenschrift (als TTF im Paket), Farbgebung nach Vorbild der Hermes-Agent-Webseite (nur Stil, keine fremden Logos/Bilder). Mit **(A)** markierte Details hat der Agent entschieden.

## Bezug
Neue Funktion außerhalb der ursprünglichen MVP-Linie (Bedienbarkeit, Vorführung). Komponenten: `service/` (gemeinsamer Anwendungsteil für CLI und Web: Port `Transcoder`, `Carrier`, Pfadprüfungen, `VideoTranscoder`), `web/` (Server, Arbeitsordner, Aufträge, Seite), `cli/app.py` (Befehl `serve`), `justfile` (`just serve`).

## Story
Als Nutzer:in will ich `just serve` starten und im Browser unter `http://localhost:3000` Dateien hochladen, mit allen Einstellungen umwandeln (auch mit Trägerfilm), zurückholen, prüfen und herunterladen. Nichts soll nach dem Beenden liegen bleiben.

## Verhalten
- **Start:** `vidstore serve [--host 127.0.0.1] [--port 3000] [--max-upload-mb 1024] [--max-workspace-mb 2048] [--max-disk-mb 8192]` (letzteres seit Spec 11, S2); `just serve` ruft das auf und reicht Optionen durch (Marcos Wunsch: `just serve --port 8080`). Standard nur `127.0.0.1`.
- **Arbeitsordner:** ein temporärer Ordner, beim Start angelegt, beim Beenden (normal oder Strg+C) gelöscht. Dateien liegen unter zufälliger ID (`uuid4().hex`); der Originalname ist nur Datenfeld. Bei hartem Abbruch (kill -9) bleibt der Ordner liegen (bekannte Grenze; Pfad wird beim Start ausgegeben).
- **Dateien:** hochladen (multipart), auflisten (ID, Name, Größe, Art `video`/`file`, Herkunft `upload`/`result`, Zeit), herunterladen (Originalname, sicher im `Content-Disposition`-Kopf), löschen.
- **Grenzen:** hochgeladene Datei > 1 GB oder Summe der Uploads > 2 GB → `413` mit Meldung; die Teildatei wird entfernt. Leerer Dateiname → `400`. Ergebnisse von Aufträgen zählen nicht zur Grenze (A) – ein Video ist oft mehrfach so groß wie die Datei.
- **Aufträge:** `encode` (Datei, Preset, optionale Werte wie die CLI, optional Trägerfilm-ID + Stärke, Selbstprüfung an/aus), `decode` (Video-ID), `verify` (Datei-ID + Video-ID). Laufen im Hintergrund, **einer nach dem anderen** (eine Warteschlange, ein Arbeits-Thread). Zustände `queued` → `running` → `done` | `failed`. Ergebnis von encode/decode wird eine neue Datei im Arbeitsordner (Herkunft `result`); verify liefert `matches: true/false`.
- **Schätzung:** `POST /api/info` (Datei-ID + Einstellungen) → Nutzbytes/Bild, Frames, Dauer (wie `vidstore info`).
- **Fehler:** erwartete Fehler (`VidstoreError`, ungültige Eingaben) → `{"error": "…"}` mit 4xx; nie ein Stacktrace. Fehler eines Auftrags stehen im Auftrag (`failed`, `error`), der Server läuft weiter.
- **Seite:** eine HTML-Seite mit einfachem JS (kein Build-Schritt). Auf Marcos Wunsch **alle Eingabeoptionen der CLI mit sinnvollen Standardwerten**: Panel „Encode“ (Datei, Preset; Farbtiefe, Zellgröße, Breite, Höhe, fps, Wiederholung, FEC – vorbelegt aus dem Preset, „Reset to preset“; Trägerfilm (nur Videos) + Stärke-Regler (Standard 32, nur mit Träger aktiv; Grau dann gesperrt); Selbstprüfung (an); Ausgabename (Standard: Name + `.mp4`); Live-Schätzung), Panel „Decode“ (Video, Ausgabename, Standard: gespeicherter Name), Panel „Verify“ (Datei, Video), Dateien (Hochladen per Ziehen/Auswahl mit Fortschritt, Liste, Download, Löschen), Auftragsliste mit Status, Dauer und Download. `--force` entfällt (Ergebnisse überschreiben nie etwas). Texte Englisch. Dateinamen werden nur als Text eingesetzt (`textContent`), nie als HTML.
- **Gestaltung:** Schrift Courier Prime (OFL, `web/static/fonts/`, mit Lizenzdatei), Hintergrund kräftiges Blau, Text gebrochenes Weiß, Navigation in Großbuchstaben mit Sperrung, große Überschrift, helle Vollfläche als Hauptknopf, durchscheinender Zweitknopf, dunkelblaue Felder mit feiner Kante (A: genaue Farbwerte).

## Fortschritt und Restzeit (Ergänzung auf Marcos Wunsch)
- Der Dienst meldet während der Arbeit `(Phase, erledigt, gesamt)` über eine optionale Rückruffunktion; ohne Rückruf ändert sich nichts.
  - **Encode:** gesamt ist vorab exakt bekannt: `(4 + m + d) · repeat` Bilder (`stream.frame_count`). Mit Selbstprüfung zählen beide Durchläufe (Phasen `encoding`, dann `checking`), gesamt = 2 · Bilder, damit der Balken nie zurückspringt.
  - **Decode/Verify:** Phase `decoding`; gesamt ist erst nach den META-Bildern bekannt (`(4 + m + d) · repeat`), vorher `null` („searching header“). `erledigt` wird nie größer als gesamt angezeigt.
- Der Auftrag speichert Phase, erledigt, gesamt. Die API liefert dazu `progress` (0–1) und `remaining_seconds` = verstrichene Zeit · (gesamt − erledigt) / erledigt (A); `null`, solange gesamt unbekannt oder noch nichts erledigt ist.
- Die Seite zeigt bei laufenden Aufträgen einen Balken mit Prozent, Phase, „noch etwa mm:ss“ und die voraussichtliche Uhrzeit des Endes; in den ersten 2 Sekunden „estimating…“ (A), weil die Schätzung am Anfang schwankt.
- Wartende Aufträge zeigen keine Schätzung (A).

## API
| Methode | Pfad | Antwort |
|---|---|---|
| GET | `/` | Seite |
| GET | `/api/presets` | Presets mit Werten, Grenzen der Optionen |
| GET | `/api/files` | Liste |
| POST | `/api/files` | hochgeladene Datei (201) |
| GET | `/api/files/{id}` | Download |
| DELETE | `/api/files/{id}` | 204 |
| POST | `/api/info` | Schätzung |
| POST | `/api/jobs` | Auftrag (202) |
| GET | `/api/jobs`, `/api/jobs/{id}` | Status |

Unbekannte oder ungültige ID (nicht 32 Hex-Zeichen) → `404`.

## Umbau vorab (ohne Verhaltensänderung)
`cli/pipeline.py` und `cli/transcoder.py` ziehen nach `service/` um; CLI und Web importieren von dort. Import-Regeln: `cli` und `web` unabhängig voneinander; `service` importiert weder `cli` noch `web`; `domain`, `codec`, `video` importieren keines davon. Bestehende Tests ändern nur ihre Importpfade.

## Akzeptanzkriterien
1. **Given** der Server startet, **Then** existiert der Arbeitsordner; **When** er stoppt, **Then** ist er weg (auch mit Dateien darin).
2. **Given** ein Upload, **Then** erscheint er in der Liste mit Name/Größe/Art, der Download liefert dieselben Bytes und den Originalnamen; nach `DELETE` ist er weg (auch auf der Platte).
3. **Given** ein Name wie `../../etc/passwd` oder `<img src=x onerror=alert(1)>.txt`, **Then** wird nur unter der ID gespeichert, kein Pfad außerhalb des Ordners entsteht, der Name kommt unverändert als Daten zurück, der Download-Kopf ist sicher.
4. **Given** Datei über der Grenze oder Ordner voll, **Then** `413`, nichts bleibt liegen.
5. **Given** eine ID wie `..`, `abc`, eine unbekannte ID, **Then** `404`.
6. **Given** ein `encode`-Auftrag (echt, kleines Profil), dann `decode` des Ergebnisses, **Then** bitgenau; `verify` meldet `matches: true`, mit anderer Datei `false`.
7. **Given** ein Auftrag mit ungültigen Werten (z. B. Grau + Träger, Zellgröße 3), **Then** `400` sofort, kein Auftrag; **Given** ein Auftrag, der beim Arbeiten scheitert (kein vidstore-Video), **Then** `failed` mit Meldung, nächster Auftrag läuft.
8. **Given** zwei Aufträge, **Then** läuft der zweite erst nach dem ersten (nie zwei gleichzeitig).
9. **Given** `POST /api/info`, **Then** dieselben Zahlen wie `vidstore info`.
10. **Given** `GET /`, **Then** HTML mit den Bedienelementen; Schrift und Stil werden ausgeliefert (`.ttf`, `.css`, `.js`).
11. **Given** `vidstore serve --help`, **Then** Optionen mit Standardwerten; Standard-Host ist `127.0.0.1`.

## Nicht im Scope
Anmeldung/Benutzer, HTTPS, mehrere Aufträge parallel, Fortschrittsbalken (Codec meldet keinen Fortschritt), Speicherung über das Programmende hinaus (also **kein** Beitrag zum Kurskriterium „persistente Daten“), Browser-Testautomatisierung.

## Entscheidungen
| # | Entscheidung | Alternative |
|---|---|---|
| W1 | FastAPI + uvicorn + python-multipart (Team) | Starlette; Standardbibliothek (ohne `cgi` in 3.13 Upload-Parsing von Hand) |
| W2 | Aufträge über einen Arbeits-Thread mit Warteschlange (Team: einer gleichzeitig) | Prozess-Pool |
| W3 | `service/` als gemeinsamer Anwendungsteil (Team) | Web importiert aus `cli/` |
| W4 | Seite als statisches HTML/JS/CSS im Paket, kein Framework (A) | React/Vue mit Build-Schritt |
| W5 | Courier Prime als Schreibmaschinenschrift (A; OFL erlaubt Bündeln) | Special Elite (Apache 2.0) |

## Bei der Umsetzung festgestellt
- `service`: `encode(…, stored_name=…)` (Uploads liegen unter ihrer ID, sonst stünde die ID als Name im Video) und `decode_to(…) -> FileInfo` (Name des Ergebnisses). Hochgeladene Namen mit Pfadanteilen werden für das Video auf den letzten Teil gekürzt (`../../docs/report.txt` → `report.txt`).
- Profilgrenzen stehen jetzt einmal in `domain/profiles.LIMITS` (Prüfung und Formular).
- Bestehende Tests änderten nur Importpfade (`cli` → `service`).
- Echter Lauf mit `just serve`: Upload, Encode, Decode, Download bitgenau; Strg+C löscht den Arbeitsordner. Startzeilen wurden zuerst gepuffert (kein Terminal) – jetzt `flush`.
- Starlette 1.x empfiehlt für den TestClient `httpx2`; nicht installiert (Herkunft ungeprüft), `httpx` läuft mit Warnung.
- Mutationsprobe: 12 von 13 sofort gefunden; „halbes Ergebnis nach Fehler entfernen“ war ungetestet (der Dienst räumt selbst auf) – Test mit absichtlich unsauberem Dienst ergänzt.
- Grenze: das JavaScript der Seite ist nicht automatisch getestet (nur Auslieferung, Syntaxprüfung und eine Sichtprüfung per Screenshot).
- Fortschritt (Ergänzung): echter Lauf mit 1 MB `bw-hd` (594 Bilder inkl. Selbstprüfung): Vorhersage nach 2,4 s 15,9 s, nach 4,7 s 17,4 s, tatsächlich 17,0 s.

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
