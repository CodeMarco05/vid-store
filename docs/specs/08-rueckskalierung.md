# Spec 08 – Auflösungssuche und Rückskalierung beim Decode

**Status: ENTWURF, umgesetzt, nicht freigegeben.** Vom Agenten (Claude) für Carlo Derouaux nach der Lückenliste zur Referenzbeschreibung entworfen und auf Wunsch direkt umgesetzt. Mit **(A)** markierte Punkte hat der Agent entschieden; Team bestätigt noch.

## Bezug
Backlog: Story 8 · Komponenten: `codec/rescale.py` (neu: bilineare Skalierung, Kandidatengrößen), `codec/stream.py` (BOOT-Suche, Rückskalierung jedes Bildes). Kein Video-Code nötig, kein neues Paket (numpy).

## Story
Als Nutzer:in will ich ein Video decodieren können, das eine Plattform verkleinert ausgeliefert hat (z. B. 1080p als 720p), damit das `youtube`-Preset seinen Zweck erfüllt.

## Verfahren (nach der Referenz)
1. **BOOT-Suche:** Für jedes Bild zuerst die eigene Größe. Nur für die **ersten 3 Bilder** zusätzlich die Standardgrößen mit etwa gleichem Seitenverhältnis (Abweichung ≤ 2 % (A)), **kleinste zuerst** (A, R4):
   - 16:9: 3840×2160, 2560×1440, 1920×1080, 1280×720, 854×480, 640×360
   - 4:3: 1440×1080, 960×720, 640×480, 480×360 (A, Auswahl)
   Je Kandidat wird das Bild bilinear auf diese Größe skaliert und mit dem festen BOOT-Layout gelesen. **Angenommen nur, wenn die im BOOT gespeicherte Breite und Höhe genau dem Kandidaten entsprechen.** Sonst weiter. Nach 300 Bildern: „no vidstore header found“ (wie Spec 05).
2. **Danach:** Alle Bilder müssen die Größe des Bildes haben, in dem BOOT gefunden wurde (ausgelieferte Größe, A); sonst `StreamError` wie bisher. Weicht die ausgelieferte Größe von der gespeicherten ab, wird **jedes** Bild bilinear auf die gespeicherte Größe zurückskaliert und dann normal gelesen.
3. Die Suche mit Fremdgrößen ist auf 3 Bilder begrenzt, damit ein fremdes Video nicht minutenlang skaliert wird (Lehre aus Anlauf 1).

## Bilineare Skalierung (`resize_bilinear(image, width, height)`)
- Pixelmitten-Ausrichtung (wie ffmpeg/OpenCV ohne „align corners“): Quellkoordinate = `(x + 0.5) · in / out − 0.5`, am Rand begrenzt; getrennt nach Zeilen und Spalten, `float32`, Ergebnis gerundet `uint8`.
- Gleiche Größe → unverändertes Bild (Kopie). Kein RGB-Bild oder Zielgröße < 1 → `InvalidParameterError`.

## Akzeptanzkriterien
1. **Given** ein konstantes Bild, **Then** bleibt es nach jeder Skalierung konstant; **Given** gleiche Größe, **Then** identisch; **Given** ein 2×2-Bild auf 4×4, **Then** die von Hand gerechneten bilinearen Werte.
2. **Given** 1280×720, **Then** Kandidaten = eigene Größe zuerst, dann die übrigen 16:9-Größen, keine 4:3-Größen und keine doppelten; **Given** 640×480, **Then** die 4:3-Größen; **Given** 1000×1000, **Then** nur die eigene Größe.
3. **Given** ein `youtube`- oder `bw-hd`-Strom, dessen Bilder mit einem **unabhängigen** Skalierer (PyAV/swscale) auf 1280×720, 854×480 oder 640×360 verkleinert wurden, **Then** Decode bitgenau.
4. **Given** 2 fremde Bilder vor dem verkleinerten Strom, **Then** gefunden (BOOT im 3. Bild); **Given** 3 fremde Bilder davor, **Then** „no vidstore header found“ (Suche nur in den ersten 3 Bildern).
5. **Given** ein BOOT, dessen gespeicherte Größe nicht zum Kandidaten passt, **Then** nicht angenommen.
6. **Given** nach dem BOOT ein Bild in anderer ausgelieferter Größe, **Then** `StreamError`.
7. **Given** fremde Bilder in 720p, **Then** höchstens 3 Bilder werden auf Fremdgrößen skaliert (Zählung der Aufrufe).
8. **(slow)** **Given** ein echtes `youtube`-mp4 (1080p), mit PyAV auf 1280×720 bei CRF 28 neu kodiert, **When** `vidstore decode`, **Then** bitgenau.

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| Video in Originalgröße | keine Skalierung (wie bisher) |
| ausgelieferte Größe nicht in der Liste, gleiches Seitenverhältnis | wird über die Liste gefunden, falls das Original darin ist |
| Original nicht in der Liste (z. B. 480×320) und verkleinert | nicht auffindbar → „no vidstore header found“ (bekannte Grenze) |
| Zuschnitt / anderes Seitenverhältnis | nicht unterstützt (später) |
| Hochskaliert ausgeliefert (720p-Original als 1080p) | über die Liste gefunden und herunterskaliert |

## Nicht im Scope
Zuschnitt erkennen, gedroppte Bilder reparieren, beliebige (nicht gelistete) Originalgrößen, Messung mit echtem Plattform-Upload (Story 6).

## Entscheidungen (vom Agenten getroffen, Team bestätigt noch)
| # | Entscheidung | Alternative |
|---|---|---|
| R1 | Eigene bilineare Skalierung in numpy (`codec/rescale.py`) | PyAV/swscale im Decoder (Codec müsste Video kennen); OpenCV (schwere Abhängigkeit) |
| R2 | 4:3-Liste 1440×1080, 960×720, 640×480, 480×360; Seitenverhältnis-Toleranz 2 % | andere Auswahl/Toleranz |
| R3 | Alle späteren Bilder müssen die ausgelieferte Größe des BOOT-Bildes haben | jedes Bild unabhängig skalieren (verdeckt Fehler) |
| R4 | Kandidaten nach Fläche aufsteigend (billige Skalierung zuerst, 4K zuletzt); bei der Umsetzung ergänzt, weil 4K zuerst die Tests von 5 s auf 21 s brachte | Reihenfolge der Liste |

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
