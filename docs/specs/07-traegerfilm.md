# Spec 07 – Trägerfilm (`--carrier`)

**Status: ENTWURF, umgesetzt, nicht freigegeben.** Vom Agenten (Claude) für Marco Brandt nach dessen technischer Beschreibung entworfen. Marco hat entschieden: Trägerfilm **auf unserem bestehenden Format** (Specs 01–05 bleiben), Rückskalierung (Auflösungssuche) **später als eigener Schritt** (Story 8). Mit **(A)** markierte Punkte hat der Agent entschieden; Team bestätigt noch.

## Bezug
Backlog: Story 10 · Komponenten: `domain/profiles.py` (Flag `carrier`, Stärke), `domain/capacity.py` (Symbole = Zellpaare), `domain/records.py` (Trägerflag im BOOT), `codec/carrier.py` (neu: Paare schreiben/lesen), `codec/stream.py` (Hintergrundbilder), `video/carrier.py` (neu: Film als endlose Bildquelle), `cli/` (Optionen, Ausgabeschutz, Port).

## Story
Als Nutzer:in will ich, dass das Video wie ein beliebiger Film aussieht und die Datei trotzdem bitgenau zurückkommt, ohne dass der Decoder den Film braucht.

## Verfahren (nach Marcos Beschreibung)
- Zwei waagerecht benachbarte Innenzellen tragen ein Symbol. Je Zeile `cols // 2` Paare; bei ungerader Spaltenzahl bleibt die letzte Innenzelle Film. Symbole = `(cols // 2) · rows`; Bytes/Bild = `Symbole · Bits // 8`.
- Je Paar und Kanal: `Mitte` = Mittelwert der Filmpixel beider Zellen, begrenzt auf `[Stärke, 255 − Stärke]`; `Vorzeichen = (Bit · 2 − 1) · Stärke`; linke Zelle = `Mitte + Vorzeichen`, rechte = `Mitte − Vorzeichen` (ganze Zelle flach).
- 1 Bit: ein Bit je Paar auf allen Kanälen. 3 Bit: ein Bit je RGB-Kanal. **2 Bit (Grau) ist mit Träger nicht erlaubt.**
- Lesen: Mittelwert der Zellmitte (Rand `cell // 4` weg) je Zelle; Bit = `links − rechts > 0` (1 Bit: Mittel über die Kanäle; 3 Bit: je Kanal). Kein Film, keine Zusatzinformation nötig.
- Rand: Schachbrett-Ring bleibt (A, für spätere Ausrichtung Story 8); übrige Pixel zeigen den Film.
- Stärke 8–120, Standard 32.
- Film: jedes Bild per **Cover** auf die Ausgabegröße skaliert und mittig zugeschnitten, nach **Zeitstempel** auf die Ausgabe-fps abgebildet, **geloopt**; die Daten bestimmen die Länge.
- Jede der `repeat`-Kopien kommt auf das **nächste** Filmbild. **BOOT-Bilder bleiben reines S/W** ohne Film.

## Format (Änderung an Spec 05)
- Das reservierte letzte Byte des BOOT-Datensatzes wird zum **Flag-Byte**: Bit 0 = Träger. Andere Bits müssen 0 sein, sonst `StreamError`. Größe bleibt 13 Byte, Formatversion bleibt 1 (A).
- Die **Stärke wird nicht gespeichert** (A): der Decoder braucht sie nicht (`links − rechts > 0`). Abweichung von Marcos Beschreibung (dort im BOOT); nur Information, kein Nutzen beim Lesen.
- Folge für Tests: Der Test „reserviertes Byte ≠ 0 wird abgelehnt“ (Spec 05) prüft jetzt „unbekanntes Flag-Bit (2) wird abgelehnt“. **Geändert, weil sich die Spec ändert**, nicht um grün zu werden.

## Bewusste Abweichungen von Marcos Beschreibung (Teamentscheidung „unser Format behalten“)
| Beschreibung | Bei uns | Grund |
|---|---|---|
| Typ 0/1/2 | Typ 1/2/3 (Spec 01) | bestehendes Format |
| BOOT `"VST1"`, Version 3, 21 Byte mit `meta_len`, Stärke | 13 Byte, Anzahl META-Bilder, Flag-Byte, keine Stärke | bestehendes Format; Stärke beim Lesen unnötig |
| gleich große FEC-Blöcke (`raw_bytes // n_blocks`) | gleichmäßige Aufteilung mit Rest (Spec 02) | nutzt jedes Byte |
| x264 `veryfast` | `medium` (Spec 06, V2) | bestehende Entscheidung |
| Dateiname auf Basisnamen kürzen | unsicheren Namen ablehnen (Spec 05) | lieber laut scheitern |
| Auflösungssuche beim Decode | später, Story 8 | Teamentscheidung |

## Schnittstelle
- `Profile(carrier: bool = False)`; `Profile(color_bits=2, carrier=True)` → `InvalidParameterError`. `check_strength(n)`, `DEFAULT_STRENGTH = 32`.
- `capacity.symbol_count(profile)`; `frame_bytes` nutzt sie.
- `codec/carrier.py`: `render_carrier(data, profile, background, strength) -> Image`, `read_carrier(image, profile) -> bytes`. Hintergrund muss `h × w × 3`, `uint8` sein.
- `stream.encode_frames(source, info, profile, background=None, strength=32)`: `background` = Iterator der Filmbilder (nötig genau dann, wenn `profile.carrier`). Endet der Iterator zu früh → `InvalidParameterError`.
- `video/carrier.py`: `carrier_frames(path, width, height, fps) -> Iterator[Image]` (endlos).
- CLI: `encode … --carrier FILM [--strength N]`, `info … --carrier FILM`. Port: `Transcoder.encode(…, carrier: Carrier | None = None)` mit `Carrier(path, strength)`. Der Fake in den CLI-Tests bekommt diesen Parameter (Port-Änderung).

## Akzeptanzkriterien
1. **Given** zufällige Daten bis `frame_bytes` und ein zufälliger, ein weißer, ein schwarzer Hintergrund, **When** `render_carrier` → `read_carrier`, **Then** gleiche Daten (1 und 3 Bit; Stärke 8, 32, 120).
2. **Given** ein Trägerbild, **Then** weicht jede Datenzelle höchstens um Stärke vom (begrenzten) Paarmittel des Films ab, und der Rand ist das Schachbrett.
3. **Given** Rauschen (σ = 4 bei Stärke 32) **oder** zerstörte Zellkanten, **Then** gleiche Daten.
4. **Given** Grau + Träger, Stärke 7 oder 121, falscher Hintergrund (Größe/Typ), zu viele Daten, **Then** `InvalidParameterError`.
5. **Given** ein Strom mit Träger (im Speicher), **Then** Round Trip bitgenau; BOOT-Bilder gleichen denen ohne Träger; Wiederholungskopien liegen auf verschiedenen Filmbildern.
6. **Given** BOOT mit Trägerflag, **Then** decodiert der Decoder ohne Film; unbekanntes Flag-Bit → `StreamError`.
7. **Given** ein Film 320×240 bei 10 fps, Ausgabe 480×320 bei 30 fps, **Then** jedes Filmbild erscheint 3-mal, Bilder sind gecovert und mittig zugeschnitten, nach dem letzten Filmbild beginnt der Film von vorn.
8. **Given** fehlender Film, Datei ohne Videostrom, Textdatei, **Then** `VideoError`.
9. **Given** `vidstore encode IN OUT.mp4 --carrier FILM`, dann `decode`, **Then** bitgenau (über echtes mp4); `verify` passt.
10. **Given** OUTPUT = FILM (auch mit `--force`, auch über anderen Pfad), FILM fehlt, `--color 2 --carrier`, `--strength 7/121`, **Then** Exit 1 mit Meldung, Film unverändert.
11. **Given** `info FILE --carrier FILM`, **Then** Nutzbytes/Bild mit halbierter Symbolzahl.

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| ungerade Zahl Innenspalten | letzte Spalte bleibt Film, Kapazität `cols // 2` |
| sehr heller/dunkler Film | Mitte wird begrenzt, Daten bleiben lesbar |
| Film kürzer als das Video | Film wird geloopt |
| Film mit 1 Bild | dieses Bild immer wieder |
| Film mit anderem Seitenverhältnis | Cover + mittiger Zuschnitt, keine schwarzen Balken |
| `--strength` ohne `--carrier` | Exit 1 („only with --carrier“) (A) |
| Film = Eingabe | erlaubt (wird nur gelesen) |

## Nicht im Scope
Auflösungssuche/Rückskalierung (Story 8), Ton des Films, Messung mit echter Plattform (Story 6), Stärke automatisch wählen.

## Entscheidungen (vom Agenten getroffen, Team bestätigt noch)
| # | Entscheidung | Alternative |
|---|---|---|
| C1 | Trägerflag im bisher reservierten Byte, Version bleibt 1, 13 Byte | neues Feld + Version 2 |
| C2 | Stärke nicht im BOOT (nur Encode-Option) | wie Beschreibung speichern |
| C3 | Schachbrett-Rand bleibt auch mit Träger | Film bis zum Rand |
| C4 | Paar-Zellen werden flach gefüllt (Mitte ± Stärke) | Filmtextur behalten und nur verschieben (schöner, aber unsicherer) |
| C5 | `--strength` ohne `--carrier` ist ein Fehler | still ignorieren |
| C6 | Port bekommt `carrier: Carrier | None`; Fake in Tests angepasst | Pfad im Profil (Domain kennt keine Pfade) |

## Bei der Umsetzung festgestellt
- Sichtprüfung (Verlauf als Film, 3 Bit, Stärke 32): der Film bleibt klar erkennbar, darüber ein feines Mosaik; der Schachbrett-Rand (C3) fällt deutlich auf.
- Mutationsprobe fand drei Testlücken (genaue Differenz `2 · Stärke`, gegenläufige Artefakte an Zellkanten, Teildatei = Film); Tests ergänzt.
- Ein bestehender Test (`tests/domain/test_profiles.py`) brauchte eine **reine Typ-Anpassung** (`dict[str, Any]`), weil `Profile` jetzt ein bool-Feld hat; Verhalten unverändert. Der Fake in `tests/cli/test_cli.py` bekam den neuen Port-Parameter (C6).
- Nur mit synthetischen Filmen (Zufall, Verlauf, Graustufen) und H.264 CRF 18 getestet; echter Film und Plattform-Neukodierung stehen aus (Story 6).

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
