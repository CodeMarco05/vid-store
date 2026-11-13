# Spec 01 – Chunking und Frame-Nachricht

**Status: ENTWURF, nicht freigegeben.** Vom Agenten (Claude) im Auftrag von Marco Brandt entworfen. Die früheren offenen Fragen sind vom Agenten entschieden (siehe unten), die Freigabe durch beide Teammitglieder fehlt noch. Code und Tests existieren schon auf Wunsch des Teams; Änderungen an der Spec ziehen Test- und Codeänderungen nach sich.

## Bezug
Backlog: Story 1 (Header, Prüfsummen, Frame-Index) und Teil von Story 0 · Kernfunktion: Datei in Video serialisieren · Komponenten: nur `domain` (`chunking.py`, `header.py`, `errors.py`). Kein `codec`, kein `video`, kein I/O jenseits eines übergebenen Binärstroms.

## Story
Als Entwickler:in der Pipeline möchte ich eine beliebig große Datei in gleich große Stücke zerlegen und jedes Stück als Nachricht mit Prüfsumme in einen Byte-Block fester Größe verpacken (und zurück), damit die spätere Pixel-Schicht nur Bytes in ein Raster schreiben muss und Beschädigungen erkannt werden.

## Eigenständig und austauschbar (Entwurfsvorgabe)
- Die Module hängen nur von der Standardbibliothek ab (`struct`, `zlib`, `typing`, `dataclasses`, `enum`). Keine Kenntnis von numpy, PyAV, Typer, Dateipfaden.
- Das Zerlegen steht hinter dem Protokoll `Chunker` (`split`, `join`); `FixedSizeChunker` ist die erste Implementierung und kann durch eine andere ersetzt werden, ohne die Aufrufer zu ändern.
- Die Nachricht ist von der Zerlegung unabhängig: `header.pack/unpack` kennt nur `Message`, nicht `Chunk`.

## Ein- und Ausgaben
**Chunking**
- `FixedSizeChunker(chunk_size: int)`; `split(source: BinaryIO) -> Iterator[Chunk]`; `join(chunks: Iterable[Chunk]) -> Iterator[bytes]`; `chunk_count(file_size, chunk_size) -> int`.
- `Chunk(index: int, data: bytes)`; `index` zählt ab 0. Alle Stücke außer dem letzten haben genau `chunk_size` Bytes, das letzte 1..`chunk_size`.
**Nachricht** (ein Block fester Größe `capacity`)
```
Sync 0xA5 (1) | Typ (1) | Index u32 (4) | Länge u32 (4) | CRC32 u32 (4) | Nutzdaten (Länge) | Auffüllung 0x00
```
Big-Endian. Header = 14 Bytes. `Typ`: `BOOT=1`, `META=2`, `DATA=3`. CRC32 über die Nutzdaten (ohne Auffüllung).
- `pack(message: Message, capacity: int) -> bytes` (Länge genau `capacity`); `unpack(block: bytes) -> Message`; `payload_capacity(capacity: int) -> int` (= `capacity - 14`).

## Akzeptanzkriterien
1. **Given** beliebige Bytes und `chunk_size`, **When** `split` und danach `join`, **Then** ergibt sich byteidentisch die Eingabe (Property-Test).
2. **Given** eine Datei, **When** `split`, **Then** sind alle Stücke außer dem letzten genau `chunk_size` lang, das letzte 1..`chunk_size`, Indizes 0,1,2,… lückenlos, und die Zahl der Stücke entspricht `chunk_count`.
3. **Given** ein `Message`, **When** `pack` und `unpack`, **Then** kommt dieselbe Nachricht zurück; das Ergebnis von `pack` ist genau `capacity` lang und der Rest nach den Nutzdaten ist 0x00.
4. **Given** ein gepackter Block, in dem ein Byte (Sync, Typ, Index, Länge, CRC oder Nutzdaten) verändert wurde, **When** `unpack`, **Then** wird `FrameError` geworfen (nie falsche Daten zurückgegeben). Ausnahme: Änderungen in Index oder Typ, die eine andere gültige Nachricht ergeben, sind durch die CRC nicht erkennbar (siehe Entscheidung 1).
5. **Given** ungültige Parameter (`chunk_size < 1`, `capacity` ≤ 14, Nutzdaten größer als `payload_capacity`, Index außerhalb u32, unbekannter Typ), **Then** wird ein `VidstoreError` mit verständlicher Meldung geworfen.

## Randfälle
| Fall | Erwartetes Verhalten |
|---|---|
| Leere Eingabe | 0 Stücke, `chunk_count(0, n) == 0`; `join([])` liefert nichts |
| 1 Byte | 1 Stück mit 1 Byte |
| Genau `chunk_size` Bytes | 1 Stück, kein leeres Folgestück |
| `chunk_size + 1` Bytes | 2 Stücke (voll, 1 Byte) |
| `chunk_size == 1` | ein Stück je Byte |
| Quelle liefert bei `read(n)` weniger als `n` Bytes, ohne Ende zu sein (kurze Reads) | Stücke werden trotzdem voll aufgefüllt |
| `join` mit Lücke im Index, Duplikat, falscher Reihenfolge oder zu kurzem Stück mitten drin | `ChunkSequenceError` mit Angabe des erwarteten Index |
| Nutzdaten leer (Länge 0) | gültige Nachricht (z. B. leere META) |
| Nutzdaten genau `payload_capacity` | gültig, keine Auffüllung |
| Block kürzer als 14 Bytes / kürzer als Header + Länge | `FrameError` (abgeschnitten) |
| Komplett weißer (0xFF) oder schwarzer (0x00) Block | `FrameError` (Sync fehlt); darf nie als leere gültige Nachricht gelten |
| Länge im Header größer als der Block | `FrameError` |
| Index 0 und 2³²−1 | gültig; 2³² und −1 abgelehnt |

## Nicht im Scope
Fehlerkorrektur (Reed-Solomon), Raster/Pixel, Video, sha256/Metadaten (META-Inhalt), Datei- und Pfadbehandlung, Wiederholung (`repeat`), Verschränkung.

## Entscheidungen zu den früheren offenen Fragen (vom Agenten getroffen, Team bestätigt noch)
1. **CRC-Umfang:** nur Nutzdaten (wie Briefing). Ein verändertes Index- oder Typ-Byte erkennt die CRC nicht; das wird durch die Fehlerkorrektur (Spec 02, schützt den ganzen Block) und die Strom-Logik (Reihenfolge, fehlende Indizes) abgedeckt. Dokumentiert und getestet (Akzeptanzkriterium 4).
2. **Header:** fest 14 Bytes, Big-Endian. Bestätigt.
3. **Chunk-Größe:** vom Aufrufer abgeleitet, `chunk_size = payload_capacity(max_data_size(frame_bytes))`; Chunker und Nachricht bleiben unabhängig (siehe Spec 02).

## Offene Fragen
- Keine fachlichen. (Freigabe steht aus.)

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
