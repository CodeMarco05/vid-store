# Steckbrief – vidstore

**Team:** Marco Brandt, Carlo Derouaux · **Stand:** 2026-12-06 (Abschluss; die Freigabe von Idee und Specs durch beide Mitglieder steht aus)

## Vision
Für Technikinteressierte, die ausprobieren wollen, wie weit sich Video als Datenkanal treiben lässt, ist vidstore ein Kommandozeilen-Experiment (mit lokaler Weboberfläche), das jede Datei als mp4-Video aus Pixelrastern speichert und bitgenau wieder herstellt, auch nach der Neu-Kodierung durch eine Videoplattform.

## Zielgruppe und Nutzungsszenario
Technikinteressierte und Studierende, die Grenzen messen wollen: wie viele Bits passen in ein Bild, wie viel Kompression überlebt ein Muster, wie stark muss die Fehlerkorrektur sein. Nutzende rufen `vidstore encode datei out.mp4` auf, legen das Video ab (z. B. auf einer Videoplattform) und holen die Datei später mit `vidstore decode out.mp4` zurück; beide Richtungen prüfen sich selbst über eine Prüfsumme. Es ist ein Experiment, kein verlässliches Archiv.

## Kernfunktionen (aus Nutzersicht)
1. Ich kann eine beliebig große Datei in ein mp4-Video umwandeln und wieder zurückholen (Streaming, konstanter Speicher).
2. Ich wähle Farbtiefe, Zellgröße, Auflösung, Bildrate, Wiederholung und Fehlerkorrektur oder nehme ein Preset (`bw-hd`, `bw-4k`, `color-hd`, `youtube`).
3. Das `youtube`-Preset übersteht eine verlustbehaftete Neu-Kodierung und Skalierung (Reed-Solomon-Fehlerkorrektur).
4. Encode und Decode prüfen sich selbst (CRC je Frame, sha256 je Datei) und liefern verständliche Fehler statt falscher Daten.
5. Mit `--carrier film.mp4` sieht das Ergebnis wie ein Film aus.
6. `just serve` startet eine lokale Weboberfläche (Hochladen, Umwandeln mit allen Optionen, Fortschritt, Abbrechen, Herunterladen); alles läuft auch als Container.

## Scope
| Im Scope | Bewusst nicht im Scope |
|---|---|
| Befehle `encode`, `decode`, `verify`, `info`, `presets`, `serve` | Grafische Desktop-Anwendung (die lokale Weboberfläche ist im Scope) |
| Streaming für große Dateien | Ton im Video |
| Presets und Optionen | Verschlüsselung der Daten |
| Chunking, Frame-Header mit CRC, Reed-Solomon-Fehlerkorrektur (verschränkt) | Reparatur gedroppter Frames, Zuschnitt-Erkennung |
| Rückskalierung üblicher Plattformgrößen | Garantie, dass eine Plattform das Video akzeptiert (Nutzungsbedingungen) |
| Trägerfilm-Modus, lokale Weboberfläche, Container-Image | Datenbank/Zustand zwischen Läufen (siehe Kriterien-Check, offen) |

## Kriterien-Check
| Kriterium | Stand |
|---|---|
| Persistente Daten | **OFFEN, nicht erfüllt:** vidstore ist zustandslos (Datei rein, Video raus). Entscheidung nötig: Abweichung mit Dozent abstimmen oder Persistenzteil ergänzen (z. B. SQLite-Experimentprotokoll). Siehe `docs/projekt-briefing.md` §9. |
| ≥ 3 testbare Geschäftsregeln mit Randfällen | Erfüllt (umgesetzt und getestet): Chunking (leer, 1 Byte, genau ein Chunk, +1), Frame-Header (Sync, CRC, Länge, Index-Grenzen), Fehlerkorrektur (Limit pro Block, Burst, Schaden darüber scheitert laut). Weitere: Kapazität, Profil-Grenzen, Ausgabeschutz. |
| Lauffähig | `just setup`, `just check` (Lint, Typen, Architekturregeln, Tests), `uv run vidstore ...`; dokumentiert im README. |

## Risiken und offene Fragen
- Persistente Daten (siehe oben) – Hauptrisiko für die Bewertung.
- Plattformkompression ist verlustbehaftet und unvorhersehbar: gemessen (Backlog Story 6) und am 2026-12-06 extern von Marco mit echten Uploads bei YouTube, WhatsApp und Instagram getestet, mit dem Ergebnis, dass es auf allen dreien wie gewollt funktioniert; eine Plattform kann Videos trotzdem anders neu kodieren oder löschen.
- Lizenz: PyAV (BSD-3) bündelt FFmpeg 9.0.2 mit dem Encoder libx264, und x264 steht unter der GPL. Für die Weitergabe des Container-Images ist das rechtlich nicht geprüft.
- Nutzungsbedingungen von Videoplattformen.
- Specs 01–11 sind umgesetzt, aber noch nicht von beiden Teammitgliedern freigegeben.
- Sicherheitsanalyse (2026-12-05, `docs/sicherheit.md`): 7 Befunde gemessen und behoben (Story 13, Spec 11). Bewusst nicht aufgenommen: Zugriff durch fremde Webseiten und `--host`-Warnung (die Weboberfläche läuft nur lokal). Niedrige Reste stehen in der Analyse.

## Änderungsprotokoll
| Datum | Änderung gegenüber der ersten Version | Grund |
|---|---|---|
| 2026-11-13 | Erste Fassung aus dem Projekt-Briefing | Neustart nach Feedback zum ersten Anlauf |
| 2026-12-05 | Neues Risiko: Sicherheitsbefunde S1–S7 offen (Story 13) | Sicherheits- und Stabilitätsanalyse, `docs/sicherheit.md` |
| 2026-12-06 | Abschluss: Scope um Weboberfläche und Container ergänzt, Nicht-Umgesetztes gestrichen (Binary, Zuschnitt-/Frame-Reparatur, Fortsetzen von Encodes), Risiken aktualisiert | Projektabschluss; Plattformtest extern von Marco validiert |
