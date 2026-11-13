# Spec 02 – Fehlerkorrektur (Reed-Solomon)

**Status: ENTWURF, nicht freigegeben; implementiert (`domain/fec.py`, `tests/domain/test_fec.py`, 44 Tests).** Vom Agenten (Claude) im Auftrag von Marco Brandt entworfen; alle Detailentscheidungen wurden vom Agenten getroffen und stehen unter "Entscheidungen" zur Bestätigung durch das Team. Freigabe (Namen + Datum) fehlt.

## Bezug
Backlog: Story 2 · Kernfunktion: Datei übersteht verlustbehaftete Neu-Kodierung · Komponenten: nur `domain` (`fec.py`, `errors.py`). Baut auf Spec 01 auf (Nachrichtenblock mit CRC).

## Story
Als Nutzer möchte ich, dass kleine Bildfehler durch Kompression automatisch korrigiert werden, damit meine Datei trotz leichter Beschädigung des Videos vollständig zurückkommt, und dass zu große Schäden laut gemeldet werden, damit ich nie unbemerkt falsche Daten bekomme.

## Entscheidung: Reed-Solomon (RS) über GF(2⁸) mit `reedsolo`
Gewählt: Reed-Solomon, Blöcke ≤ 255 Byte (`nsym` Paritätsbytes je Block), **verschränkt (interleaved)** im Frame, Bibliothek `reedsolo` (bereits Abhängigkeit, Public Domain, geprüft: `nsym=32` korrigiert 16 falsche Bytes, 17 → `ReedSolomonError`).
Verworfen: *Hamming* (korrigiert nur 1 Bit je Block, hilflos bei Blockartefakten), *BCH* (bitorientiert, kaum ausgereifte Python-Bibliotheken), *LDPC/Turbo* (stärker, aber keine kleine, geprüfte Python-Bibliothek, hoher Eigenaufwand und schwer testbar), *reine Wiederholung* (gibt es bereits als `repeat`, korrigiert aber nicht innerhalb eines Bildes; ergänzt RS, ersetzt es nicht), *Fountain/Raptor-Codes über Frames* (würden gedroppte Frames abfangen, Aufwand zu hoch; spätere Story).
Begründung: Kompressionsfehler treffen Gruppen benachbarter Bytes (Bursts), RS arbeitet auf Bytes und korrigiert Bursts gut; Verschränkung verteilt einen Burst auf viele Blöcke; die Bibliothek ist ausgereift und passt zur Byte-Schnittstelle von Spec 01.

## Eigenständig und austauschbar
- Nur Standardbibliothek plus `reedsolo`; `reedsolo` wird ausschließlich in `domain/fec.py` importiert. Keine Kenntnis von Bildern, Frames, Video, CLI.
- Protokoll `ErrorCorrector` (`encode`, `decode`, `encoded_size`, `max_data_size`); `ReedSolomonCorrector(nsym)` ist die erste Implementierung und kann durch eine andere ersetzt werden (z. B. LDPC), ohne die Aufrufer zu ändern.

## Ein- und Ausgaben
- `ReedSolomonCorrector(nsym: int = 32)`; gültig `2 <= nsym <= 254`.
- `encode(data: bytes) -> bytes` (Länge `encoded_size(len(data))`), `decode(encoded: bytes) -> bytes`.
- `encoded_size(data_size) -> int`, `max_data_size(total_size) -> int` (größte Datenmenge, die samt Parität in `total_size` Bytes passt).
- **Layout:** `k = 255 - nsym`; `n = ceil(D / k)` Blöcke; die `D` Datenbytes werden gleichmäßig auf `n` Blöcke verteilt (Größen differieren höchstens um 1, größere zuerst); jeder Block bekommt `nsym` Parität; gesamt `T = D + n·nsym`. Die Blöcke werden byteweise **verschränkt** abgelegt (Byte 0 aller Blöcke, dann Byte 1 …). Aus `T` allein ergibt sich `n = ceil(T/255)` und `D = T − n·nsym`, der Decoder braucht also keine Zusatzinfo.
- Fehler: `FecError` (Basis `VidstoreError`), wenn ein Block nicht korrigierbar ist oder die Länge nicht zu einem gültigen Layout passt.

## Akzeptanzkriterien
1. **Given** beliebige Daten und `nsym`, **When** `encode` und `decode` ohne Schaden, **Then** kommen dieselben Daten zurück (Property-Test).
2. **Given** ein kodierter Block mit bis zu `nsym // 2` falschen Bytes **je Block**, **When** `decode`, **Then** kommen die Originaldaten zurück.
3. **Given** ein zusammenhängender Schaden (Burst) von bis zu `n · (nsym // 2)` Bytes, **When** `decode`, **Then** kommen die Originaldaten zurück (Wirkung der Verschränkung).
4. **Given** mehr als `nsym // 2` falsche Bytes in einem Block, **When** `decode`, **Then** wird `FecError` geworfen **oder** (selten, Fehlkorrektur) es kommen falsche Daten zurück; Letzteres wird erst durch die CRC der Nachricht (Spec 01) erkannt. Test: Kette `decode` + `unpack` darf nie eine falsche Nachricht liefern.
5. **Given** ungültige Parameter (`nsym` < 2 oder > 254, `encoded` mit unmöglicher Länge, `total_size` zu klein für Parität), **Then** `InvalidParameterError` bzw. `FecError` mit verständlicher Meldung.

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| Leere Daten | `encode(b"") == b""`, `decode(b"") == b""` |
| 1 Byte Daten | 1 Block, `1 + nsym` Bytes |
| Genau `k` Daten (ein voller Block) | 1 Block, 255 Bytes |
| `k + 1` Daten | 2 Blöcke, ungleiche Größen (differieren ≤ 1) |
| Schaden genau am Limit (`nsym // 2`) und eins darüber | Limit korrigiert; darüber Fehler (Grenzwert beidseitig) |
| Schaden nur in Paritätsbytes | korrigiert wie Datenbytes |
| Ein ganzer Block zerstört, andere heil | `FecError`, nicht nur Teilergebnis |
| Alle Bytes 0x00 oder 0xFF (leeres/weißes Bild) | kein stilles Ergebnis: `FecError`, oder Ergebnis, das `unpack` über das Sync-Byte ablehnt |
| `nsym` 2 und 254 | gültig; 1 und 255 abgelehnt |
| `max_data_size` für kleine `total_size` (≤ `nsym`) | `InvalidParameterError` |
| Ungerade `nsym` | gültig, korrigiert `nsym // 2` |

## Nicht im Scope
Löschdecodierung (Erasures), Fehlerkorrektur über mehrere Frames, Abstimmung zwischen `repeat`-Kopien, Raster/Pixel, Preset-Werte (Standard `nsym` 32, `youtube` 64 werden in der Preset-Story festgelegt), Geschwindigkeitsoptimierung (`creedsolo`) – erst bei Messproblem.

## Entscheidungen (vom Agenten getroffen, Team bestätigt noch)
1. Algorithmus: Reed-Solomon (siehe oben), Bibliothek `reedsolo`.
2. Reihenfolge im Encode: Datei → Chunks → Nachrichtenblock (Spec 01, mit CRC) → **RS** → Raster. Decode umgekehrt. RS schützt damit auch den Header; die CRC fängt seltene Fehlkorrekturen ab, das Sync-Byte leere Bilder.
3. Chunk-Größe wird vom Aufrufer abgeleitet: `chunk_size = payload_capacity(max_data_size(frame_bytes))` (löst Spec 01, Frage 3).
4. Verschränkung statt Blöcke hintereinander, gleichmäßig verteilte Blockgrößen.
5. Standardwerte `nsym` 32 / `youtube` 64 als Vorschlag, Entscheidung bei den Presets.
6. Kein Eigenbau der RS-Mathematik.

## Offene Fragen
- Keine fachlichen. (Freigabe und Presets stehen aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
