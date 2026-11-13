# Spec 05 – Strom: BOOT, META und DATA als Folge von Bildern

**Status: ENTWURF, umgesetzt (05a + 05b), nicht freigegeben.** Vom Agenten (Claude) für Carlo Derouaux entworfen. Alle mit **(A)** markierten Punkte hat der Agent entschieden. Carlo hat am 2026-11-13 das Go zur Umsetzung gegeben, ohne E1–E8 zu ändern; eine formale Freigabe (Namen + Datum beider) fehlt weiterhin.

## Bezug
Backlog: Story 0 (Round Trip), Story 3 (Einbindung des Rasters), Story 4 (blockweise, konstanter Speicher), Story 7 (Fehlermeldungen beim Decodieren) · Kernfunktion: aus einer Datei wird eine Folge von Bildern und zurück · Komponenten: `domain/records.py` (neu, rein), `codec/stream.py` (neu), nutzt `chunking`, `header`, `fec`, `capacity`, `profiles`, `codec/grid`. **Kein** Video, kein PyAV: Bilder sind numpy-Arrays im Speicher.

## Story
Als Entwickler:in der Pipeline möchte ich eine Datei in eine Folge von Bildern umwandeln, die alles zum Zurückholen enthält (Einstellungen, Dateiname, Größe, Prüfsumme), und aus so einer Folge die Datei bitgenau zurückschreiben oder laut scheitern, damit Video-Schreiber und -Leser (Teilschritt 3) nur noch Bilder transportieren müssen.

## Aufteilung (Vorschlag (A))
Die Spec ist groß genug für zwei Commits:
- **05a – Datensätze** (`domain/records.py`, rein, ohne numpy): BOOT-Datensatz und META-Datensatz packen/entpacken und prüfen.
- **05b – Strom** (`codec/stream.py`): Bilderfolge erzeugen und lesen, Wiederholungen, Lücken, Prüfsumme.

## Format
**Strom:** `BOOT × 4 | META × m | DATA × d`; jedes logische Bild erscheint `repeat`-mal hintereinander.

**Jedes Bild:** `grid.render(fec.encode(header.pack(message, k)))` mit `k = fec.max_data_size(frame_bytes(profil))`. Lesen umgekehrt: `grid.read` → die ersten `fec.encoded_size(k)` Bytes → `fec.decode` → `header.unpack`.

**BOOT-Bild** (A): festes Profil, ohne Vorwissen lesbar: 1 Bit, Zelle 16, `nsym` 32, Auflösung = Auflösung des Bildes selbst (der Decoder nimmt sie aus der Bildgröße). Nachricht Typ `BOOT`, Index 0–3 (Kopie-Nummer). Nutzdaten = **BOOT-Datensatz**, fest 13 Byte, Big-Endian (A):

| Feld | Typ | Bedeutung |
|---|---|---|
| Formatversion | u8 | `1`; andere Werte werden abgelehnt |
| Farbtiefe | u8 | 1–3 |
| Zellgröße | u8 | 4–64 |
| fps | u8 | 1–60 |
| Wiederholung | u8 | 1–10 |
| nsym | u8 | 2–254 |
| Breite | u16 | wie Profil |
| Höhe | u16 | wie Profil |
| META-Bilder `m` | u16 | ≥ 1 |
| Flags | u8 | Bit 0 = Träger (seit Spec 07); andere Bits 0 |

Entpacken baut daraus ein `Profile`; ungültige Werte → Fehler (die Prüfung aus `Profile` gilt).

**META-Bilder:** Nachricht Typ `META`, Index 0…m−1. Die Nutzdaten aller META-Bilder hintereinander ergeben den **META-Datensatz**, msgspec/msgpack (A): `{name: str, size: int, sha256: str}`.
- `name`: nur der Dateiname, 1–255 Byte UTF-8, kein `/`, `\`, kein NUL, nicht `.` oder `..`.
- `size`: ≥ 0.
- `sha256`: 64 Kleinbuchstaben-Hexzeichen.

**DATA-Bilder:** Nachricht Typ `DATA`, Index 0…d−1, Nutzdaten = Chunk `i` aus `FixedSizeChunker(payload_per_frame(profil))`; `d = chunk_count(size, payload_per_frame)`. Leere Datei: `d = 0`.

## Schnittstelle
- `domain/records.py`: `BootRecord` (Profil + `meta_frames`), `pack_boot`/`unpack_boot`; `FileInfo(name, size, sha256)`, `pack_meta`/`unpack_meta`; `file_info(source, name) -> FileInfo` (liest den Strom einmal blockweise, spult danach zurück).
- `codec/stream.py`:
  - `encode_frames(source: BinaryIO, info: FileInfo, profile: Profile) -> Iterator[Image]` – erzeugt Bild für Bild (konstanter Speicher); Wiederholungen sind dasselbe Array-Objekt (A, nur lesen).
  - `decode_frames(images: Iterable[Image], sink: BinaryIO) -> FileInfo` – schreibt die Daten fortlaufend in `sink` und gibt den geprüften META-Datensatz zurück.
- Neue Fehlerklasse `StreamError(VidstoreError)` (A) für Fehler des Stroms (kein BOOT, Lücke, Prüfsumme). Beschädigte Einzelbilder bleiben `FrameError`/`FecError` und werden intern behandelt.

## Regeln (fachlich)
1. **Lieber laut scheitern als falsche Datei:** `decode_frames` gibt nur zurück, wenn alle `d` DATA-Bilder da sind, die Länge `size` und sha256 stimmen. Sonst `StreamError`. Die bis dahin in `sink` geschriebenen Bytes sind dann ungültig; der Aufrufer schreibt in `.part` und löscht sie (Teilschritt 3).
2. **Wiederholung heilt:** Ein beschädigtes Bild wird übersprungen. Es fehlt erst, wenn **keine** Kopie seines Index lesbar war.
3. **Lücken werden benannt:** Fehlende DATA-Indizes (auch am Ende, wenn das Video zu früh endet) stehen in der Meldung (höchstens die ersten 10, dazu die Anzahl).
4. **Doppelte Bilder** (gleicher Typ und Index wie das vorige gelesene) werden übersprungen. Ein Index **kleiner** als erwartet mit **anderem** Inhalt, ein Index **≥ d** oder META/BOOT mitten in den Daten → `StreamError` (mehr Daten als angekündigt / falsche Reihenfolge).
5. **BOOT-Suche:** Der Decoder liest Bilder mit dem BOOT-Profil, bis ein BOOT-Datensatz gelesen ist, höchstens die ersten 300 Bilder (A); sonst `StreamError("no vidstore header found")`. Weitere BOOT-Kopien werden übersprungen, **auch wenn das Datenprofil zufällig dem BOOT-Profil gleicht** (Typ `BOOT` wird nie als Daten gelesen – Lehre aus Anlauf 1).
6. **Encode lehnt ab, was nicht lesbar wäre:** Profil, bei dem der BOOT-Datensatz nicht in ein BOOT-Bild passt (zu kleine Auflösung für Zelle 16) oder das keine Nutzdaten trägt → `InvalidParameterError` mit Hinweis. `info.size` passt nicht zur tatsächlichen Länge des Stroms → `InvalidParameterError`.
7. **META wird geprüft, bevor Daten geschrieben werden:** unsicherer Name (Pfadanteile) oder ungültige Felder → `StreamError`. Der Name wird später nur als Vorschlag für die Ausgabedatei genutzt; Pfadprüfung bleibt in `cli/pipeline.py`.

## Akzeptanzkriterien
1. **Given** beliebige Bytes (0 B, 1 B, genau ein DATA-Bild, ein Bild + 1 B, mehrere Bilder) und Profile `bw-hd`, `color-hd`, ein kleines Testprofil, **When** `encode_frames` → `decode_frames`, **Then** gleiche Bytes und gleicher `FileInfo` (Property-Test).
2. **Given** ein Profil mit `repeat` = r, **Then** liefert `encode_frames` genau `(4 + m + d) · r` Bilder (gleich `capacity.plan` bei bekannter META-Größe).
3. **Given** `repeat` ≥ 2 und je Index ist genau eine Kopie zerstört (weißes/zufälliges Bild), **Then** Decode gelingt.
4. **Given** `repeat` = 1 und ein DATA-Bild fehlt oder ist zerstört, **Then** `StreamError`, die Meldung nennt den Index.
5. **Given** der Strom endet nach der Hälfte der DATA-Bilder, **Then** `StreamError` mit fehlenden Indizes.
6. **Given** ein manipuliertes DATA-Bild mit gültigem CRC aber anderem Inhalt (bewusst gebaut), **Then** `StreamError` wegen sha256.
7. **Given** nur weiße Bilder, nur schwarze Bilder oder Rauschen, **Then** `StreamError("no vidstore header found")` nach höchstens 300 Bildern.
8. **Given** ein Datenprofil gleich dem BOOT-Profil (1 Bit, Zelle 16, nsym 32), **Then** Round Trip gelingt (Regressionstest).
9. **Given** BOOT-Datensatz mit Formatversion 2 oder ungültigem Feld, **Then** klare Fehlermeldung.
10. **Given** META mit Namen `../x`, `a/b`, `""`, `..`, 256 Byte, NUL, **Then** `StreamError`, nichts in `sink` geschrieben.
11. `encode_frames` hält nie mehr als ein DATA-Chunk der Eingabe gleichzeitig (Test mit einem Strom, der mitzählt, wie viel auf einmal gelesen wird).

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| Leere Datei | BOOT + META, keine DATA-Bilder; Decode liefert 0 Byte, sha256 der leeren Eingabe |
| Datei genau `n · payload` | `n` volle DATA-Bilder, kein leeres letztes |
| META größer als ein Bild | mehrere META-Bilder, `m` steht im BOOT |
| Leere Bildfolge | `StreamError("no vidstore header found")` |
| Nur BOOT, kein META | `StreamError` (META fehlt) |
| Alle BOOT-Kopien zerstört außer einer | Decode gelingt |
| Kleinste Auflösung 64×64 | `InvalidParameterError` (BOOT passt nicht), Meldung nennt Abhilfe |
| `info.size` ≠ tatsächliche Länge | `InvalidParameterError` beim Encode |

## Nicht im Scope
Video schreiben/lesen, `.part`/atomares Umbenennen, Selbstprüfung nach dem Encode (Teilschritt 3), Rückskalierung (Story 8), Trägerfilm (Story 10), Parallelisierung, Laufzeitmessung (kommt mit dem Video).

## Zur Entscheidung (vom Agenten getroffen, Carlo prüft; Alternativen)
| # | Vorschlag des Agenten | Alternative(n) |
|---|---|---|
| E1 | Aufteilung in 05a (Datensätze) und 05b (Strom), zwei Commits | alles in einem Schritt |
| E2 | BOOT-Datensatz als feste 13-Byte-Struktur (`struct`) | ebenfalls msgspec (flexibler, aber größer und abhängig von der Bibliothek beim ersten Lesen) |
| E3 | BOOT-Bild: 1 Bit, Zelle 16, nsym 32, 4 Kopien | Zelle 32 (robuster, braucht ≥ 1024 px), mehr/weniger Kopien |
| E4 | META als msgspec/msgpack | JSON (lesbar, Standardbibliothek, etwas größer) |
| E5 | BOOT-Suche bis 300 Bilder | kleiner (schneller Abbruch bei falscher Datei) |
| E6 | Doppelte Bilder nur gegen das **vorige** gelesene Bild prüfen (Strom ist geordnet) | Menge aller gesehenen Indizes (verträgt Umordnung, mehr Speicher) |
| E7 | Neue Fehlerklasse `StreamError` | vorhandene `ChunkSequenceError`/`FrameError` mitbenutzen |
| E8 | `decode_frames` schreibt fortlaufend, Prüfung erst am Ende; Aufräumen macht der Aufrufer | alles im Speicher sammeln, erst nach Prüfung schreiben (einfacher, aber Speicher = Dateigröße) |

## Bei der Umsetzung ergänzt (vom Agenten, Team bestätigt noch)
- `pack_meta`/`file_info` prüfen den Namen schon beim Encode (`InvalidParameterError`), nicht erst beim Decode.
- Jedes DATA-Bild muss genau `payload_per_frame` Bytes tragen, das letzte genau den Rest; sonst `StreamError` („data frame i has … bytes“), noch vor der sha256-Prüfung.
- Ein fehlendes oder unlesbares META-Bild ergibt `StreamError` („metadata“) statt eines Programmfehlers (durch die Mutationsprobe als ungetestet aufgefallen, Test ergänzt).
- Bild in anderer Größe mitten im Strom → `StreamError`.
- `render_message`/`read_message`/`boot_profile` sind öffentlich (für Tests und später `info VIDEO`).

## Offene Fragen
- E1–E8 wurden ohne Änderung übernommen (Go von Carlo); Freigabe beider steht aus.

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
| 2026-11-13 | Reserviertes Byte wird Flag-Byte (Bit 0 = Träger); Test „reserviertes Byte ≠ 0“ prüft jetzt „unbekanntes Flag-Bit“ | Spec 07 (Trägerfilm); Spec noch nicht freigegeben, Änderung offen vermerkt |
