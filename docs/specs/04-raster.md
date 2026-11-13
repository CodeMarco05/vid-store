# Spec 04 – Raster: Bytes ↔ Pixelzellen eines Bildes

**Status: ENTWURF, nicht freigegeben.** Vom Agenten (Claude) für Marco Brandt entworfen. Die Formatvorschläge (Rand als Ring aus einer Zelle, Bit 1 = dunkel, Abtasten der Zellmitte) hat Marco im Plan zum nächsten Schritt angenommen ("klingt vernünftig"); die Details unten hat der Agent entschieden. Freigabe (Namen + Datum) fehlt.

## Bezug
Backlog: Story 3 · Kernfunktion: Daten stecken in Videobildern · Komponenten: `codec/grid.py` (numpy), `domain/capacity.py` (Rastergröße). **Kein** Video, kein PyAV, kein Header, keine Fehlerkorrektur: das Raster trägt nur rohe Bytes.

## Story
Als Entwickler:in der Pipeline möchte ich einen Byte-Block als Raster großer Zellen in ein RGB-Bild schreiben und aus einem (leicht verfälschten) Bild wieder lesen, damit ein Videobild Daten tragen kann.

## Format
- Bild: `height × width × 3`, `uint8`, RGB. Zellraster: `rows = height // cell − 2`, `cols = width // cell − 2` (aus `domain/capacity.grid_shape`).
- **Rand:** ein Ring aus Zellen ringsum als Schachbrett; Zelle (0, 0) oben links ist schwarz. Pixel rechts/unten, die nicht in ein ganzes Zellraster passen, bleiben weiß.
- **Daten:** innen, zeilenweise von oben links. Bits MSB zuerst, `color_bits` Bits je Zelle. Restbits (Raster größer als die Daten) sind 0.
- **Farben** (Bit 1 = dunkel):
  - 1 Bit: 0 → weiß (255), 1 → schwarz (0)
  - 2 Bit: Symbol 0, 1, 2, 3 → Grau 255, 170, 85, 0
  - 3 Bit: je ein Bit für R, G, B; Bit 1 → Kanal 0, Bit 0 → Kanal 255 (8 Farben)
- **Lesen:** je Zelle der Mittelwert des inneren Quadrats (Rand von `cell // 4` Pixel weggelassen), dann Schwelle: 1 Bit Graumittel < 128 → 1; 2 Bit nächstgelegene Graustufe; 3 Bit je Kanal < 128 → 1.
- Kapazität: `frame_bytes(profile) = rows · cols · color_bits // 8` (wie bisher in `capacity.py`).

## Schnittstelle
- `render(data: bytes, profile) -> np.ndarray` (Bild); `read(image, profile) -> bytes` (immer `frame_bytes(profile)` Bytes).
- Fehler: `InvalidParameterError`, wenn `data` länger als `frame_bytes` ist oder das Bild nicht `height × width × 3` hat (Rückskalierung ist Story 8).

## Akzeptanzkriterien
1. **Given** beliebige Daten bis `frame_bytes`, **When** `render` und `read`, **Then** beginnen die gelesenen Bytes mit den Daten, der Rest ist 0 (je Farbtiefe 1, 2, 3; Property-Test).
2. **Given** ein Bild mit Rauschen (normalverteilt, σ = 30 bei 1 Bit, σ = 15 bei 2 und 3 Bit) **oder** mit weichgezeichneten Zellkanten, **When** `read`, **Then** dieselben Daten.
   Ebenso, wenn die äußeren `cell // 4` Pixel jeder Zelle komplett verfälscht sind (Artefakte an Zellkanten), und – nur bei 1 und 3 Bit – bei Kontrastverlust (Werte von 0–255 auf 80–175 gestaucht).
3. **Given** ein Profil, dessen Zellgröße die Auflösung nicht teilt, **Then** stimmt die Bildgröße und die Restpixel sind weiß.
4. **Given** zu lange Daten oder ein Bild in falscher Größe, **Then** `InvalidParameterError`.
5. Der Rand ist ein Schachbrett mit schwarzer Ecke oben links; ein gesetztes erstes Bit macht die erste Datenzelle dunkel.

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| Leere Daten | Bild mit Rand, alle Datenzellen weiß; `read` liefert nur Nullen |
| Daten genau `frame_bytes` | alles belegt |
| `frame_bytes + 1` | `InvalidParameterError` |
| Bitzahl des Rasters kein Vielfaches von 8 (z. B. 3 Bit) | Restzellen 0, `read` liefert genau `frame_bytes` |
| Kleinste Zelle 4 (inneres Quadrat 2×2) | funktioniert |
| Komplett weißes / schwarzes Bild | liest Nullen bzw. Einsen; als Nachricht lehnt es später das Sync-Byte ab (Spec 01) |
| Graustufenbild statt RGB (2D) | `InvalidParameterError` |
| 2 Bit bei Kontrastverlust (80–175) | **bekannte Grenze:** feste Graustufen verschieben sich auf die Nachbarstufe, Daten falsch (Test dokumentiert das). Abhilfe später: Stufen am Rand kalibrieren oder für Plattformen 1 Bit nutzen (`youtube`-Preset ist 1 Bit). |

## Nicht im Scope
Video, Header/CRC/Fehlerkorrektur (andere Specs), Rückskalierung und Rand-Erkennung zur Ausrichtung (Story 8), Trägerfilm, Laufzeitoptimierung über numpy hinaus.

## Entscheidungen (vom Agenten getroffen, Team bestätigt noch)
1. Graustufen 255/170/85/0 (gleichmäßig, 85 Abstand) und Lesen nach nächster Stufe.
2. Mittelwert des inneren Quadrats statt eines einzelnen Pixels (robuster gegen Rauschen und Blockartefakte).
3. `read` liefert immer die volle Rasterkapazität; die tatsächliche Länge steht im Nachrichtenheader (Spec 01).
4. Rastergröße einmal in `domain/capacity.grid_shape`, damit Kapazitätsrechnung und Raster nie auseinanderlaufen.

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
