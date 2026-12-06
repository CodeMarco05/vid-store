# Reflexion des KI-Einsatzes – Marco Brandt

> **Gerüst, noch nicht die Reflexion.** Der Text wird von Marco Brandt selbst geschrieben (Vorgabe des Bewertungsrasters: nicht vom Agenten). Unten stehen nur die Belege aus Tagebuch und Historie als Material; alles zwischen den Hinweisen ist zu ersetzen.

## Aufbau (je Beispiel)
1. Konkreter Anlass mit Beleg (Commit oder Tagebucheintrag)
2. Ursache
3. Konsequenz für das eigene Vorgehen
4. Grenze oder Risiko (auch rechtlich oder ethisch: Urheberrecht und Lizenzen, Verantwortung für generierten Code)

Nicht ausreichend laut Raster: „hat gut funktioniert“, „KI-Code sollte man immer prüfen“.

## Material aus Tagebuch und Historie (Belege, keine Auswertung)
- Tagebuch 2026-11-13 „Chunking und Frame-Nachricht“ (`36b8708`): Code vor Freigabe der Spec; Mutationsprobe lief wegen `sed -i` auf macOS gar nicht.
- Tagebuch 2026-12-05 „Sicherheits- und Stabilitätsanalyse“ (`2c50601`): Befunde des Agenten gestrichen (Host/Origin, `--host`).
- Tagebuch 2026-12-05 „Härtung“ (`782233f`, `a2004c5`, `cb4b3e2`, `1223eb5`): bei S1 bewusst von der Analyse abgewichen; Agent committete zuerst auf `main`; unsichtbare Richtungszeichen in Testdateien.
- Tagebuch 2026-12-06 „paralleles Rendern“ (`b4f315f`): gemessen, nicht übernommen.
- Weboberfläche (`bfa48b1`): Upload-Grenze 1 GB statt Vorschlag 500 MB; Agent traf beim Stoppen den Browser-Prozess.
- Mögliche Grenzen/Risiken: GPL-Anteil libx264 im Container-Image, nicht geprüft; Specs von keiner Person freigegeben; Plattformtest nur extern.
