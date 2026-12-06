# Reflexion des KI-Einsatzes – Carlo Derouaux

## Einleitung

Meine Teile von vidstore habe ich mit einem KI-Agenten umgesetzt (Claude Sonnet 5.5 und Opus 5.5
im Agent-Modus): Fehlerkorrektur, CLI, Strom (BOOT, META, DATA), Rückskalierung, justfile und
Container. Der Agent hat jeweils Spec, Tests und Code geschrieben und die Dokumentation gepflegt.
Ich habe Aufträge formuliert, Rückfragen beantwortet, Pläne freigegeben und die Ergebnisse geprüft.

Die Belege stehen im Tagebuch (`docs/tagebuch.md`), in `project-course/entries/` und in der
Git-Historie. Dort sind die Hauptchats mit den Modellen dokumentiert, die den Code geschrieben
haben. Die Architekturentscheidungen haben wir zusätzlich in getrennten Chats beraten, die nicht
Teil der Dokumentation sind.

Im Folgenden beschreibe ich fünf Fälle, danach die automatisierten Schleifen, die in meinen Teilen
getragen haben, weitere Fehler des Agenten sowie die Grenzen und Risiken, die ich in unserem
Projekt sehe.

## 1. Blinder Textersatz beschädigte Code (CLI, `08b0bc5`)

**Anlass.** Beim Umbenennen von Parametern in der CLI ersetzte der Agent Text an mehreren Stellen
auf einmal. Dabei wurde aus `profile.` ein `prosource.`, und zwei Ausgabetexte wurden zu
„Prosource:“ und „not a source“.

**Ursache.** Der Ersatz traf einen Teilstring, der auch in anderen Namen vorkommt. ruff fand eine
Stelle. Die anderen beiden fand erst ein `diff` gegen die Sicherung, weil kein Test diese
Ausgabetexte abdeckte.

**Konsequenz.** Wir sind auf die Sicherung zurückgegangen und haben nur die eine beabsichtigte
Änderung angewendet. Zusätzlich gibt es einen Test für die Zeile `Profile:`, und die Regel „Code
nie per blindem Textersatz umbauen, danach immer `diff`en“ steht in `AGENTS.md` und `CLAUDE.md`.
Ich habe daraus mitgenommen, dass sich Ausgabetexte ohne Test unbemerkt ändern können. Grüne Tests
genügen dafür nicht.

**Grenze.** Das Muster kann wiederkehren, solange der Agent Dateien per Mustersuche ersetzt. Die
Regel ist nur eine Anweisung und wird nicht automatisch geprüft. Im Container-Schritt führte der
Agent trotzdem noch ein überflüssiges `sed -i` aus, das eine Dockerfile-Zeile durch sich selbst
ersetzte. Ich habe geprüft, dass die Datei unverändert blieb.

## 2. Grüne Tests ohne Aussagekraft (Fehlerkorrektur und Strom, `81f0adb`, `87b458f`)

**Anlass.** Die Fehlerkorrektur (44 Tests) war beim ersten Lauf sofort grün, ebenso der Strom
(110 Tests).

**Ursache.** Der Agent schreibt Tests und Code aus derselben Spec. Ein Test, der sofort grün ist,
kann auch schlicht nichts Wesentliches prüfen.

**Konsequenz.** Die Mutationsprobe hat das sichtbar gemacht. Bei der Fehlerkorrektur wurden alle
sieben eingebauten Fehler gefunden. Beim Strom überlebten zwei von 17: Ein zu kleines BOOT-Bild
war nie getestet, und ein verlorenes META-Bild hätte den Decoder mit einem `AssertionError`
abstürzen lassen statt mit einer klaren Meldung. Beide Lücken haben wir mit Tests geschlossen. Ich
vertraue grünen Tests seitdem erst nach einer solchen Probe.

**Grenze.** Wir haben Schäden nur durch Byte-Flips und synthetische Bilder simuliert (weiße Bilder,
Rauschen, fehlende Bilder). Erst der echte Upload bei YouTube, WhatsApp und Instagram (Marco,
2026-12-06) hat das mit echter Plattformkompression gegengeprüft; er liegt nicht im Repository.
Die Mutationen wählt der Agent selbst; die Probe ist daher nur so gut wie seine Ideen. Außerdem setzt der Strom geordnete Bilder
voraus (Entscheidung E6). Ordnet eine Plattform Bilder um oder verwirft sie in großer Zahl, ist das
nicht abgedeckt.

## 3. Die Laufzeit deckte einen Entwurfsfehler auf (Rückskalierung, `3970c15`, `ef35fd3`)

**Anlass.** Die Auflösungssuche in den ersten drei Bildern probierte die Kandidaten in der
Reihenfolge der Liste, also zuerst 4K. Dadurch wurden die Codec-Tests von etwa 5 s auf etwa 21 s
langsamer.

**Ursache.** Ein 4K-Bild kostet das Vierfache an Rechenzeit, und die Reihenfolge war nirgends als
Anforderung festgehalten.

**Konsequenz.** Aufgefallen ist es an der Laufzeit, nicht an einem fehlgeschlagenen Test. Die
Kandidaten werden jetzt nach Fläche sortiert, kleinste zuerst. Die Mutationsprobe zeigte, dass
diese Reihenfolge ungetestet war, weil sie nur die Geschwindigkeit betrifft. Sie steht nun als
eigener Punkt in Spec 08 (R4) und hat einen eigenen Test.

**Grenze.** Das Original muss eine Standardgröße haben, sonst findet die Suche es nach dem
Skalieren nicht. Die Plattform haben wir nur mit unserer eigenen Neukodierung simuliert (swscale
und x264 mit CRF 28). Ob YouTube stärker skaliert und komprimiert, hat Marco am 2026-12-06 mit einem echten Upload bei
YouTube, WhatsApp und Instagram geprüft; es funktionierte auf allen dreien wie gewollt, belegt ist
das nur außerhalb des Repositorys.

## 4. Meine Entscheidungen und wo ich dem Agenten gefolgt bin

**Vorab.** Beim Strom habe ich die acht Entscheidungen des Agenten (E1–E8) ohne Änderung
übernommen, darunter BOOT als feste 13-Byte-Struktur, vier Kopien und msgspec für META. Ich habe
sie zuvor in einem getrennten Chat beraten und für tragfähig befunden. Das Ergebnis war also eine
geprüfte Übernahme und keine Entscheidung gegen die KI, und ich halte das ausdrücklich fest. Ein
Risiko dabei: Der Agent schrieb seinen nächsten Prompt selbst, sodass dieser seine eigenen
Annahmen enthielt. Die Spec führt sie deshalb mit Alternativen auf.

**Eigene Entscheidungen.**

- Beim Container fragte der Agent nach, welche Registry mit „Artifactory“ gemeint ist. Ich habe
  die GitLab Container Registry und den kurzen Commit-Hash als Tag gewählt (`276c351`, `8b2b259`).
  Der Agent hätte sonst gegen ein externes System gebaut, das wir nicht haben.
- Beim justfile habe ich die Vorlage nicht übernommen, sondern an unsere CLI angepasst: `--color 3`
  statt `color`, `info` nur für Dateien, kein `build`, weil es zu dem Zeitpunkt kein PyInstaller-Binary gab
  (`20048bd`; das Binary wurde später gestrichen und durch das Container-Image ersetzt). Jedes Rezept wurde einmal ausgeführt. Dabei fiel ein Fehler im `fmt`-Rezept auf, das
  nach einem Lint-Fund nie formatierte.
- Bei der CLI wurde der Vorschlag verworfen, Wertebereiche über Typer `min`/`max` zu prüfen. Das
  liefert nur Exit 2 und eine allgemeine Meldung statt der Meldung aus der Domain.

**Grenze.** Eine Architektur- oder Designentscheidung gegen einen Vorschlag des Agenten kann ich
aus meinen dokumentierten Schritten nicht belegen. Die Abwägungen aus den Beratungschats sind
nicht Teil der Dokumentation und daher für Dritte nicht nachvollziehbar.

## 5. Eine Entscheidung des Agenten mit Risiko (Container, `8b2b259`)

**Anlass.** Für den Image-Build in der Pipeline wählte der Agent nach lokalen Tests Kaniko, weil
Buildah ohne Privilegien scheitert (`unshare(CLONE_NEWUSER)`) und Docker-in-Docker einen
privilegierten Runner benötigt.

**Ursache.** Unser Runner ist nicht privilegiert, und das können wir nicht ändern.

**Konsequenz.** Ich habe die Wahl übernommen und das Risiko im Entscheidungsprotokoll notiert:
Kaniko ist upstream archiviert und erhält keine Sicherheitsupdates. Wir müssen es ersetzen, sobald
ein geeigneter Runner verfügbar ist.

**Grenze.** Der Job wurde nur lokal gegen eine Test-Registry mit Passwort geprüft. Ob die Registry
im Projekt aktiviert ist und der Runner Kaniko erlaubt, zeigt erst der erste Start in GitLab, den
ich nie beobachtet habe. Ein Probelauf mit Buildah schien außerdem zu gelingen, weil eine
Shell-Pipe (`tail`) den Fehlercode verschluckte. Das habe ich an den Fehlerzeilen darüber erkannt.

## Automatisierte Schleifen, die getragen haben

In meinen Schritten gab es Abläufe, bei denen der Agent mit einem Auftrag eine ganze Prüfschleife
selbst durchlaufen hat. Das war oft der Teil, der am besten funktioniert hat, mit klaren Grenzen.

- **Mutationsprobe nach jedem Schritt.** Der Agent baute gezielt Fehler ein (7 bei der
  Fehlerkorrektur, 17 beim Strom, 10 bei der Rückskalierung), ließ die Tests laufen und stellte das
  Original wieder her. Beim Strom fand das zwei echte Testlücken, bei der Rückskalierung die
  ungetestete Reihenfolge. Grenze: Die Mutationen wählt derselbe Agent, der Code und Tests
  geschrieben hat.
- **Container: Bauen, testen, korrigieren in einem Lauf (`8b2b259`).** Auf den Auftrag „Dockerfile,
  Compose und Build-Schritt, lokal verifizieren“ hat der Agent Image gebaut, Weboberfläche und CLI
  im Container geprüft, Compose und Health-Check getestet und beim Buildah-Fehler selbst auf Kaniko
  gewechselt. Das spart viele einzelne Aufträge. Grenze: Er prüft nur lokal. Dass die Pipeline in
  GitLab das Image baut, wurde nicht beobachtet.
- **`just showcase-all` als Ein-Befehl-Abnahme (`20048bd`).** Ein Befehl erzeugt Beispieltext und
  -film, codiert sieben Varianten, decodiert und vergleicht mit `cmp`; alle sieben waren bitgenau
  (ca. 83 s). Dazu führte der Agent jedes Rezept einmal aus, was den `fmt`-Fehler fand. Grenze: Es
  belegt nur unseren eigenen Rundlauf mit einem synthetischen Film.

## Weitere Fehler des Agenten

- Eine zuerst geschriebene Test-Konstruktion war fehlerhaft (ein DATA-Bild ein Byte zu groß). Das
  fiel auf, bevor es Code gab.
- Das Skript `scripts/make_sample.py` entstand vor seinen Tests. Die Tests waren sofort grün und
  wurden nie rot gesehen.
- Ein Testlauf aus einem fremden Verzeichnis scheiterte, weil `uv` dort kein Projekt fand. Das war
  ein Fehler im Testaufbau und nicht im justfile.
- Der README-Test der CLI-Beispiele lief zunächst mit Zusatzoptionen und musste mit den genauen
  README-Befehlen wiederholt werden.

Gemeinsam ist diesen Fehlern, dass sie plausibel aussahen. Gefunden habe ich sie durch
Laufzeiten, Diffs und die Mutationsprobe, nicht am Ergebnis „grün“.

## Grenzen und Risiken in unserem Projekt

**Nachvollziehbarkeit der Beratung.** Wir haben alle Specs und Architekturentscheidungen
durchgesehen und in eigenen Chats besprochen. Diese Chats liegen nicht im Repository. Die Specs
tragen außerdem weiterhin den Status „Entwurf“, weil die formale Freigabe mit Namen und Datum
nicht eingetragen wurde.

**Lizenz.** PyAV bündelt FFmpeg mit libx264 (GPL). Das Container-Image enthält es, und die
Weitergabe haben wir rechtlich nicht geprüft. Die Verantwortung dafür liegt bei uns, nicht beim
Modell.

**Archivierte Abhängigkeit.** Kaniko (siehe oben). Das Image ist nicht ausdrücklich als
multi-arch gebaut; ich gehe davon aus, dass es nur für die Architektur des Runners entsteht, habe
das aber nicht geprüft.

**Urheberrecht.** Ich kann nicht prüfen, ob der generierte Code Teile fremder Projekte nachbildet.
Die Regel „jede neue Abhängigkeit vor der Aufnahme prüfen (existiert, nötig, aktuell, Lizenz)“
steht in `docs/architektur.md`; die Schrift Courier Prime (SIL OFL) liegt mit Lizenzdatei im
Projekt. Ein Prüfergebnis je Paket haben wir nicht festgehalten. Das ersetzt keine eigene Prüfung.
Unbekannte Pakete hat der Agent nicht installiert, etwa `httpx2` wegen des Verdachts auf
Typosquatting (Entscheidungsprotokoll).

**Testgrenzen.** Im Repository gibt es keinen Plattform-Upload als Test, nur unsere eigene
Neukodierung; der echte Upload bei YouTube, WhatsApp und Instagram (Marco, 2026-12-06) ist
außerhalb des Repositorys erfolgt. Die Showcases (`just showcase-all`) belegen nur unseren eigenen Rundlauf mit einem synthetischen Film.
Ein echter Film steht aus.

**Verantwortung.** Der Agent hat fast den gesamten Code geschrieben. Ist etwas davon fehlerhaft,
ist es dennoch meine Abgabe. Aufbau, Schichten und Ablauf kann ich erklären. Bei den
Reed-Solomon-Details und den Kompressionsartefakten bin ich weniger sicher.

## Vertiefung: wo mein Vorgehen an Grenzen stößt

**Von mir freigegebene Annahmen anderer.** Die Entscheidungen E1–E8 habe ich nach einer eigenen
Beratung übernommen. Dass sie „tragfähig“ waren, wissen wir erst, weil die Tests und der spätere
Plattformtest nichts Gegenteiliges gezeigt haben. Eine Übernahme ohne Gegenvorschlag ist keine
schlechte Entscheidung, aber sie belegt nicht, dass ich Alternativen gleichwertig bewertet habe.
Ich habe sie auf dem Papier (Spec) sichtbar gemacht, den Vergleich selbst aber nicht
dokumentiert.

**Lieferkette beim Image-Build.** Der Job `build-image` läuft mit den Zugangsdaten der Pipeline
und führt ein archiviertes Werkzeug (Kaniko) aus, das keine Sicherheitsupdates mehr bekommt. Wir
haben die Wahl nur lokal geprüft. Das Risiko ist klein, solange der Job manuell und nur für unser
Repository läuft, aber es ist ein Risiko, das wir bewusst eingegangen sind, weil kein privilegierter
Runner zur Verfügung steht. Das Image enthält außerdem libx264 (GPL) ohne dass wir die Folgen für die
Weitergabe geklärt haben.

**Zugangsdaten beim Agenten.** Ich habe für das Pushen einen persönlichen Zugriffstoken in die
lokale, ignorierte Datei gegeben, die der Agent lesen darf. Das schützt vor einem Commit, nicht
davor, dass der Token in Ausgaben des Agenten oder im Chat landet. Im Projekt ist das einmal
passiert (ein Befehl zeigte die Datei im Klartext an); den Token sollte ich deshalb neu ausstellen.
Zugangsdaten gehören nicht in die Reichweite eines Agenten, dessen Ausgaben ich nicht kontrolliere.

## Was ich künftig anders machen würde

1. Die Freigabe der Specs mit Namen und Datum eintragen.
2. Die Ergebnisse der Beratungschats zu größeren Entscheidungen (wie E1–E8) kurz in der
   Dokumentation festhalten, damit die Abwägung nachvollziehbar bleibt.
3. Prüfungen und Skripte zuerst auf Wirksamkeit testen: Test rot sehen, Mutation tatsächlich
   angewendet?
4. Den Image-Build früh in GitLab auslösen, statt ihn nur lokal zu simulieren.
5. Lizenzfragen (GPL im Image) vor der Weitergabe klären.
