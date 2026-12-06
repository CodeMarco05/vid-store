# Reflexion des KI-Einsatzes – Carlo Derouaux

> **Gerüst, noch nicht die Reflexion.** Der Text wird von Carlo Derouaux selbst geschrieben (Vorgabe des Bewertungsrasters: nicht vom Agenten). Unten stehen nur die Belege aus Tagebuch und Historie als Material; alles zwischen den Hinweisen ist zu ersetzen.

## Aufbau (je Beispiel)
1. Konkreter Anlass mit Beleg (Commit oder Tagebucheintrag)
2. Ursache
3. Konsequenz für das eigene Vorgehen
4. Grenze oder Risiko (auch rechtlich oder ethisch: Urheberrecht und Lizenzen, Verantwortung für generierten Code)

Nicht ausreichend laut Raster: „hat gut funktioniert“, „KI-Code sollte man immer prüfen“.

## Material aus Tagebuch und Historie (Belege, keine Auswertung)
- Tagebuch „Fehlerkorrektur: Umsetzung“ (`81f0adb`): Schaden nur durch Byte-Flips simuliert, nicht durch echte Kompression.
- Tagebuch „CLI mit Befehlen“ (`08b0bc5`): Textersatz machte aus `profile.` ein `prosource.`; Test und Regel in `AGENTS.md` ergänzt.
- Tagebuch „Rückskalierung“ (`ef35fd3`): 4K zuerst probiert, Reihenfolge „kleinste zuerst“; Grenze: Original muss Standardgröße sein.
- Tagebuch „justfile“ (`20048bd`): Vorlage angepasst; Fehler im `fmt`-Rezept erst beim Ausführen gefunden.
- Tagebuch „Container“ (`276c351`, `8b2b259`): GitLab Registry statt Artifactory; Kaniko (archiviert) vom Agenten gewählt, Risiko notiert.
- Härtung (`782233f`, `0a2a39a`, `ba5fb0d`, `32da2db`): S1, S2, S6, S7.
- Mögliche Grenzen/Risiken: archiviertes Kaniko, erster `build-image`-Lauf nie beobachtet, GPL-Anteil im Image.
