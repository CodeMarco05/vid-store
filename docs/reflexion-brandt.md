# Reflexion des KI-Einsatzes – Marco Brandt

## Einleitung

Ich habe vidstore mit einem KI-Agenten entwickelt (Claude Sonnet 5.5 und Opus 5.5 im Agent-Modus).
Der Agent hat die Specs entworfen, Tests und Code geschrieben und die Dokumentation gepflegt. Meine
Aufgabe bestand darin, Aufträge zu formulieren, Pläne freizugeben oder zu ändern, die Ergebnisse zu
prüfen und zu entscheiden, was übernommen wird.

Die Arbeitsteilung war in der Praxis weniger klar, als sie klingt. Der Agent liefert in kurzer Zeit
mehr Code, als ich im selben Zeitraum sorgfältig lesen kann. Der Schwerpunkt meiner Arbeit lag
deshalb auf der Prüfung und darauf, Stellen zu erkennen, an denen ich einem Ergebnis nicht
vertrauen darf.

Die Belege stehen im Tagebuch (`docs/tagebuch.md`), in `project-course/entries/` und in der
Git-Historie. Dort sind die Hauptchats mit den Modellen dokumentiert, die den Code geschrieben
haben. Die Architekturentscheidungen haben wir zusätzlich in getrennten Chats beraten, die nicht
Teil der Dokumentation sind. Dort habe ich Vorschläge des Agenten mit Alternativen abgewogen,
bevor ich sie im Hauptchat freigegeben oder geändert habe. Das Ergebnis dieser Beratung steht
im Entscheidungsprotokoll (`docs/architektur.md`), der Beratungsverlauf selbst nicht.

Im Folgenden beschreibe ich fünf Fälle, in denen etwas fehlschlug oder ich anders entschieden habe
als der Agent, danach die automatisierten Schleifen, die in diesem Projekt gut getragen haben,
weitere Fehler des Agenten sowie die Grenzen und Risiken, die ich in unserem Projekt sehe.

## 1. Eine Mutationsprobe, die nicht lief (Chunking, `36b8708`)

**Anlass.** Im ersten Schritt (Story 1) baute der Agent gezielt Fehler in den Code ein, um zu
prüfen, ob die Tests sie erkennen. Das Ergebnis sah so aus, als finde kein einziger Test etwas.
Das hätte bedeutet, dass die 50 Tests wertlos sind.

**Ursache.** Der Agent hatte `sed -i` in der Linux-Schreibweise verwendet, die unter macOS nicht
funktioniert. Die Fehler wurden nie eingebaut und konnten deshalb nicht gefunden werden. Ich habe
das an der Fehlerausgabe bemerkt, nicht am Ergebnis. Wer nur die Zusammenfassung liest, hätte
entweder den Tests misstraut oder dem Agenten geglaubt.

**Konsequenz.** Die Probe wurde mit einem Python-Skript wiederholt. Seitdem gilt in `AGENTS.md` die
Regel, zuerst zu prüfen, ob die Änderung tatsächlich angewendet wurde. Später kam eine zweite Lehre
hinzu: Veralteter Bytecode hatte nach einer Mutation Fehler vorgetäuscht, daher läuft die Probe mit
`PYTHONDONTWRITEBYTECODE=1`. Im selben Schritt entstand außerdem Code vor der Freigabe der Spec.
Das habe ich im Tagebuch offen vermerkt, statt es nachträglich zu glätten.

**Grenze.** Ein Prüfwerkzeug, das nichts tut, ist von einem Test, der nichts findet, nicht zu
unterscheiden. Die Mutationsprobe hat im Projekt später mehrfach echte Testlücken aufgedeckt
(Raster, Strom, Trägerfilm, Härtung). Sie stammt jedoch ebenfalls vom Agenten, und ich habe die
Mutationen nicht selbst ausgewählt. Ihre Aussagekraft hängt davon ab, welche Fehler sich der Agent
einfallen lässt.

## 2. Befunde der Sicherheitsanalyse gestrichen (`2c50601`)

**Anlass.** Ich habe den Agenten das gesamte Projekt auf Sicherheitsprobleme und Absturzstellen
prüfen lassen. Er las den Code aller Schichten und stellte Verdachtsstellen mit kleinen Skripten
nach. Zusätzlich stufte er als „hoch“ ein, dass die Weboberfläche weder `Host` noch `Origin`
prüft und keine Sicherheits-Header setzt, und dass `--host` ohne Warnung und ohne Anmeldung
möglich ist.

**Entscheidung gegen den Agenten.** Ich habe beide Befunde nicht als Befunde aufgenommen, weil die
Oberfläche nur über `localhost` läuft; im Container ist der Port in `compose.yaml` ausschließlich an
`127.0.0.1` gebunden. Sie stehen nicht mehr in der Befundliste von `docs/sicherheit.md`, die übrigen
Befunde wurden neu nummeriert. Als Entscheidung bleibt sie sichtbar: `docs/sicherheit.md` (Abschnitt
„Auftrag und Vorgehen“, mit Datum 2026-12-05), Steckbrief, Tagebuch und Eintrag `021` nennen, dass wir das Thema gesehen und
bewusst nicht behandelt haben.

**Ursache des Konflikts.** Der Agent legte ein allgemeines Bedrohungsmodell für Webanwendungen
zugrunde. Unser Modell ist enger: vidstore ist in erster Linie ein Kommandozeilenwerkzeug, und die
Weboberfläche ist nur eine Ergänzung dazu, damit man dieselben Funktionen im Browser bedienen kann.
Sie ist nicht als Serveranwendung gedacht. Es gibt keine Konten, keine Anmeldung und keine
Trennung zwischen Nutzenden, also nichts, was einen Mehrbenutzerbetrieb absichern würde. Dazu
kommt ein praktischer Grund: Encode und Decode sind rechenintensiv (rund 17 s je MB samt
Selbstprüfung, Reed-Solomon in reinem Python), ein Server mit mehreren Nutzenden wäre damit schnell
ausgelastet. Das Werkzeug läuft deshalb lokal auf dem Rechner der Person, die es benutzt. Aus
diesem Modell folgt, dass Host-/Origin-Prüfung und Anmeldung nicht fehlen, sondern nicht zum Zweck
gehören. Beide Sichtweisen sind begründbar. Welche gilt, musste ich entscheiden und nicht der
Agent.

**Grenze.** Meine Begründung gilt nur, solange niemand `--host` verwendet und das Werkzeug nicht doch als Server betrieben wird. Auch bei `localhost`
kann eine fremde Webseite im Browser Anfragen an einen lokalen Server senden, etwa über
DNS-Rebinding. Ich halte das Risiko für gering, die Aussage „nicht relevant“ war jedoch zu stark:
Es ist ein akzeptiertes Restrisiko, kein Nicht-Risiko. Dass es als Abgrenzung mit Begründung und
Datum dokumentiert ist, statt spurlos zu fehlen, war die richtige Korrektur; die Befunde selbst
(Host/Origin, Sicherheits-Header, `--host`-Warnung) haben wir nicht umgesetzt.

## 3. Abweichung vom Lösungsvorschlag (S1, `782233f`)

**Anlass.** Der schwerwiegendste Befund war, dass ein manipuliertes Video den Decoder mit einer
riesigen Liste „fehlender Bilder“ zum Stillstand bringt. Der Agent hatte das gemessen: 40 Byte je
behauptetem Bild; bei einer behaupteten Größe von 10¹⁵ Byte hing der Decoder über fünf Minuten.

**Entscheidung.** Die Korrektur zählt die fehlenden Bilder, statt sie aufzulisten (nun 4 ms und
1,8 MB Speicher). Die zusätzliche Regel aus der Analyse, einen DATA-Index oberhalb der Bildzahl
abzulehnen, habe ich bewusst weggelassen. Das Zählen genügt, und die Regel könnte echte Videos mit
einer langen Lücke abweisen. Ich habe also weniger umgesetzt als vorgeschlagen.

**Konsequenz.** Jeden Befund habe ich einzeln, mit Regressionstest und mit Prüfung durch einen
zweiten Agenten beheben lassen (S1 `782233f`, S5 `a2004c5`, S6 `ba5fb0d`, S3 `cb4b3e2`, S2 `0a2a39a`,
S4 `1223eb5`, S7 `32da2db`). Die Arbeit lief in meiner Sitzung; die Commits haben wir abwechselnd
unter unseren Namen angelegt (S1, S2, S6, S7 unter Carlo, S3, S4, S5 unter mir). Die Git-Historie
zeigt deshalb nicht, wer einen Schritt angestoßen hat; das Tagebuch führt mich als Autor. Der
Prüf-Agent fand Fehler in meinem eigenen Vorgehen: Mein `serve`-Test war grün, weil er einen Fehler
simulierte, den uvicorn nie auslöst. Mein Test der Upload-Grenze hätte auch eine Prüfung bestanden,
die erst am Ende erfolgt. Beide Tests habe ich korrigiert; sie prüfen die Grenze nun während des
Laufs.

**Grenze.** Grüne Tests beweisen nichts, wenn sie dieselbe falsche Annahme enthalten wie der Code.
Beide Agenten haben außerdem ähnliche Schwächen: Der Prüf-Agent ist ein zweites Modell derselben
Art und kein unabhängiger Mensch. Ungelöst bleibt beispielsweise, dass Starlette jeden Upload
zunächst in einen temporären Ordner schreibt, bevor unser Code ihn sieht.

## 4. Eingrenzung des Umfangs (Trägerfilm, `6bc65df`, `4ce44d0`)

**Anlass.** Ich hatte dem Agenten eine vollständige technische Formatbeschreibung mitgegeben (mit
`VST1`, Datensatztypen, anderen FEC-Blöcken und Auflösungssuche). Der Agent begann nicht mit dem
Bau, sondern fragte nach, weil die Beschreibung an mehreren Stellen von unserem bereits
umgesetzten Format abwich.

**Entscheidung.** Ich habe gegen meine eigene Vorlage entschieden: Es wird nur der Trägerfilm auf
dem bestehenden Format umgesetzt, die Auflösungssuche folgt als eigener Schritt (Story 8). Die
Abweichungen sind in Spec 07 aufgeführt. Ein Umbau der Specs 01–05 hätte mehr verändert, als zwei
Personen prüfen können, und der Schritt wäre nicht mehr einzeln testbar gewesen.

**Grenze.** Der Fehler lag bei mir: Ich hatte die Vorlage nicht mit dem Projektstand abgeglichen.
Ein Agent, der ohne Rückfrage umsetzt, hätte den Widerspruch in den Code übernommen. Dass dieser
Agent nachgefragt hat, war nicht garantiert. Ich betrachte es nicht als verlässliche Eigenschaft.

## 5. Gemessen, aber nicht übernommen (paralleles Rendern, `b4f315f`)

**Anlass.** Ich wollte wissen, ob ein Prozess-Pool die Umwandlung beschleunigt. Der Auftrag
lautete ausdrücklich, nur zu testen und zu berichten.

**Ergebnis.** Zunächst wurde die Zeit je Stufe gemessen, danach entstanden vier Prototypen. Encode
wurde bis zu 1,5-mal schneller, Decode bis zu 2,4-mal, das normale `encode` mit Selbstprüfung sank
von 17,5 s auf 10,1 s. Die erzeugten Videos sind byte-identisch mit dem seriellen Ergebnis. Dennoch
ist die Änderung nicht im Produkt.

**Begründung.** Der Gewinn ist moderat, die Kosten sind real: Der Pool muss bei Abbruch und
Plattengrenze sauber beendet werden, er belegt alle Kerne und benötigt mehr Speicher. Außerdem
müssen wir den Code zu zweit erklären können. Zusätzlicher Code, den nicht beide von uns vollständig
durchdringen, wäre für einen Faktor von 1,7 ein schlechter Tausch.

**Grenze.** Die Zahlen stammen von einer Maschine, einem Preset und einem Lauf je Wert. Sie sind
ein Hinweis, kein Beweis. Auch hier habe ich nur teilweise selbst entschieden: Das Tagebuch hält
fest, dass die Entscheidung beim Team liegt; im Backlog (Story 11) steht der Versuch als „gemessen,
nicht übernommen“.

## Automatisierte Schleifen, die getragen haben

Neben den Fehlern gab es Arbeitsweisen, die gut funktioniert haben, weil sie sich selbst prüfen
und ich sie mit einem Auftrag anstoßen konnte. Ich nenne auch hier, wo sie an Grenzen kamen.

- **Befund für Befund mit Prüf-Agent (Härtung, `782233f` bis `32da2db`).** Auf meinen Auftrag, die
  Befunde „der Reihe nach“ zu beheben und jeden Schritt von einem Subagenten prüfen zu lassen, lief
  je Befund dieselbe Schleife: Spec-Abschnitt, rote Tests, Fix, `just check`, Mutationsprobe,
  Prüf-Agent, Freigabe durch mich vor dem Commit. Der Prüf-Agent fand echte Mängel: einen
  `serve`-Test, der einen Fehler simulierte statt ihn auszulösen (uvicorn beendet sich bei belegtem
  Port selbst), einen Absturz bei ungültigem UTF-8 im Dateinamen, zu schwache Tests der
  Upload-Grenze und eine Aufräumung, die nur zufällig lief. Grenze: Der Prüf-Agent ist dasselbe
  Modell, die Freigabe vor jedem Commit blieb bei mir.
- **Messen vor Bauen.** Beim Sicherheitsthema und beim parallelen Rendern ließ ich zuerst messen
  (Skripte, Zeit je Stufe, vier Prototypen) und erst danach entscheiden. Das hat bei S1 aus einem
  Verdacht eine belegte Zahl gemacht (40 Byte je Bild) und beim Pool davon abgehalten, einen Faktor
  1,7 mit viel Zusatzcode zu erkaufen. Grenze: Die Messskripte liegen nicht im Repository.
- **Ein Befehl für alles.** `just check` (Lint, mypy strict, Architekturregeln, 823 Tests) macht die
  Prüfung wiederholbar, und `import-linter` lässt den Agenten die 6 Schichtregeln nicht
  stillschweigend verletzen. Das ist die Schleife, auf die ich mich am meisten verlassen habe. Grenze: Sie prüft, was
  wir schon als Regel oder Test formuliert haben, nicht, ob es das Richtige war.

## Weitere Fehler des Agenten

- Beim Beenden des Testservers traf der Agent einen Prozess meines Browsers statt des Servers
  (`bfa48b1`). Er hatte den ersten Prozess auf Port 3000 gewählt, und das war ein Hilfsprozess
  von Chrome.
- Er committete zunächst auf `main` statt auf `dev`. Ich habe das vor dem Push bemerkt; auf `main`
  wurde nichts gepusht.
- Er schrieb unsichtbare Richtungszeichen (U+202E) in drei Testdateien. Die Tests blieben grün;
  verraten hat es erst ein fehlgeschlagener Edit. Ein Test sichert dies jetzt ab.
- Die erste Messung in der Sicherheitsanalyse hing über fünf Minuten, und die „korrigierte“
  Fassung enthielt denselben Fehler.
- Einen nur aus dem Code abgeleiteten Befund stellte er im Chat so dar, als sei er gemessen. In
  der Dokumentation ist er als abgeleitet gekennzeichnet.
- Beim Lesen der lokalen Autorendatei für den Push gab ein Befehl den Zugriffstoken einer Person
  im Klartext in die Konsole und damit in den Gesprächsverlauf aus, weil mein Maskierungsmuster
  die Zeile nicht erfasste. Der Token stand nie in Git, ist aber nun an einer Stelle, an der er
  nicht sein sollte, und sollte neu ausgestellt werden.
Gemeinsam ist diesen Fehlern, dass sie plausibel aussahen und die Tests nicht störten. Bemerkt
habe ich sie beim Lesen von Ausgaben und Diffs, nicht am Ergebnis „grün“.

## Grenzen und Risiken in unserem Projekt

**Lizenz.** PyAV bündelt FFmpeg mit dem Encoder libx264, der unter der GPL steht. Die Weitergabe
des Container-Images haben wir rechtlich nicht geprüft. Das ist in Steckbrief und Architektur
vermerkt, aber nicht gelöst. Der Agent hat die Abhängigkeit vorgeschlagen und die Lizenzen der
übrigen Pakete geprüft. Die Verantwortung für die Weitergabe liegt bei uns, nicht beim Modell.

**Urheberrecht und Vorbilder.** Für die Weboberfläche habe ich dem Agenten ein Bildschirmfoto einer
fremden Webseite als Vorlage für Farben und Stil gegeben. Er hat nur Stil und Farbgebung
übernommen, mit eigenen Linien und ohne Logos oder Bilder. Die Schrift Courier Prime (SIL OFL)
liegt mit Lizenzdatei im Projekt. Ob der generierte Code Teile fremder Projekte nachbildet, kann
ich nicht prüfen.

**Archivierte Abhängigkeit.** Für den Image-Build wurde Kaniko gewählt, ein archiviertes Projekt
ohne Sicherheitsupdates. Das betrifft Carlos Teil; das Risiko ist im Entscheidungsprotokoll
vermerkt. Den ersten Lauf des Jobs in GitLab habe ich nicht beobachtet.

**Nachvollziehbarkeit der Beratung.** Wir haben alle Specs und Architekturentscheidungen
durchgesehen und in eigenen Chats besprochen. Diese Beratungschats liegen nicht im Repository.
Wer nur die Dokumentation liest, sieht deshalb die Entscheidung und den Hauptchat, aber nicht
immer die Abwägung dahinter. Die Specs tragen außerdem weiterhin den Status „Entwurf“, weil die
formale Freigabe mit Namen und Datum nicht eingetragen wurde.

**Testgrenzen.** Das Datenformat wurde mit synthetischen Schäden und mit echter Neukodierung durch
ffmpeg geprüft. Dazu kam ein echter Upload bei YouTube, WhatsApp und Instagram, den ich am
2026-12-06 noch einmal selbst durchgeführt habe; er funktionierte auf allen drei wie gewollt. Er ist außerhalb des Repositorys erfolgt und daher
nicht als Test belegt, und drei Plattformen an einem Tag sind eine Stichprobe: Plattformen ändern
ihre Kodierung, ohne dass wir es merken. Die JavaScript-Seite
der Weboberfläche hat keine automatisierten Verhaltenstests (zwei Tests lesen `app.js` nur als
Datei). Mit rund 17 s je MB ist das Werkzeug für große
Dateien unpraktisch langsam.

**Sicherheit.** Die Analyse beruht auf einem engen Modell (lokale Nutzung). Nicht abgedeckt sind
sehr große Bilder in manipulierten Videos, FFmpeg als Angriffsfläche sowie `pip-licenses` und
`gitleaks`.

**Verantwortung.** Der Agent hat fast den gesamten Code geschrieben. Ist etwas davon fehlerhaft,
ist es dennoch meine Abgabe. Ich darf daher nur übernehmen, was ich erklären kann. Bei den
Reed-Solomon-Parametern und den Details der Kompression bin ich weniger sicher als bei der
Architektur und den Schichtregeln.

## Vertiefung: wo unser Vorgehen selbst an Grenzen stößt

**Spec, Test und Code stammen aus einer Hand.** Der Agent hat die Specs entworfen, danach die Tests
und den Code. Das macht gemeinsame Fehlannahmen wahrscheinlich: Der `serve`-Test in S1 und der
Upload-Test in S2 waren dafür Belege. Dagegen helfen Mutationsprobe, Prüf-Agent und echte Läufe,
sie ersetzen aber keine unabhängige Sicht. Unabhängiger waren die Pipeline in GitLab (Lint und Tests, grün) und der
externe Plattformtest (YouTube, WhatsApp, Instagram); Letzterer ist nicht im Repository belegt.

**Der Prozess ist strenger beschrieben, als wir ihn gelebt haben.** `AGENTS.md` und `CLAUDE.md`
verlangen Spec, Freigabe beider Personen, Tests, dann Code. In der Praxis stehen alle elf Specs auf
„Entwurf“, bei Spec 01 entstand der Code vor der Freigabe, bei weiteren Schritten auf Wunsch des
Teams. Wir haben das jeweils vermerkt, aber ein Leser der Regeln würde mehr Disziplin erwarten, als
das Repository zeigt. Die Spezifikationsqualität leidet darunter, auch wenn die Specs inhaltlich
gepflegt sind.

**Zweck und Missbrauch.** vidstore legt beliebige Dateien in Videos ab, die auf Plattformen
hochgeladen werden sollen, und deren Nutzungsbedingungen das möglicherweise nicht erlauben (im
Steckbrief als Risiko vermerkt, nicht gelöst). Der Trägerfilm-Modus macht ein Video bewusst
ununterscheidbar von einem normalen Film. Das ist technisch reizvoll und in unserem Experiment
harmlos, aber dieselbe Eigenschaft eignet sich, um Daten unbemerkt zu verstecken oder abzuziehen.
Wir haben das nicht technisch begrenzt, sondern nur als Experiment beschrieben. Die Verantwortung
für den Einsatz liegt bei den Nutzenden, die Verantwortung für das Bereitstellen bei uns.

**Zugangsdaten und Kontext beim Agenten.** Der Agent liest Projektdateien und führt Befehle aus, und
alles, was dabei ausgegeben wird, liegt im Gesprächsverlauf und wird an den Anbieter des Modells
gesendet. Die Regel „Zugangsdaten nur in der lokalen, ignorierten Datei“ schützt Git, nicht den
Chat. Im Projekt ist genau das passiert (siehe „Weitere Fehler“). Konsequenz: Zugangsdaten nur mit
Rechten, die wir im Zweifel widerrufen können, und nie von einem Befehl ausgeben lassen, der die
Datei als Ganzes anzeigt.

**Nicht wiederholbar.** Wir haben mit zwei Modellen (Sonnet 5.5, Opus 5.5) und ohne festen
Zufallswert gearbeitet. Dieselben Aufträge würden nicht dasselbe Ergebnis liefern. Reproduzierbar
ist das Produkt (Tests, `uv.lock`), nicht der Weg dorthin. Deshalb sind die Protokolle in
`project-course/` und das Tagebuch das eigentliche Ergebnis der Dokumentation, nicht ein Beiwerk.

## Was ich künftig anders machen würde

1. Die Freigabe der Specs mit Namen und Datum eintragen und die wichtigsten Ergebnisse der
   Beratungschats in die Dokumentation übernehmen, damit sie nachvollziehbar sind.
2. Entscheidungen gegen den Agenten von Anfang an mit der Gegenseite und Datum dokumentieren
   (bei Host/Origin kam das erst nachträglich in `docs/sicherheit.md`), statt Befunde zu entfernen.
3. Jede Prüfung zuerst auf ihre Wirksamkeit testen: Wurde die Mutation angewendet? Schlägt der
   Test fehl, wenn er es soll?
4. Lizenzfragen früh klären und nicht erst bei der Weitergabe des Images.
5. Früher im Projekt mehr eigene, kleine Gegenentscheidungen treffen. Bei der Fehlerkorrektur habe
   ich die Wahl des Agenten (Reed-Solomon) im Wesentlichen übernommen. Sie war nach Prüfung
   sachlich richtig, aber keine eigene Entscheidung.
