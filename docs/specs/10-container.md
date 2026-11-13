# Spec 10 – Container-Image, Compose und Build in der Pipeline

**Status: ENTWURF, umgesetzt, nicht freigegeben.** Vom Agenten (Claude) für Carlo Derouaux nach dessen Auftrag entworfen („Dockerfile, Docker Compose und Build-Schritt in der Pipeline; lokal mit Docker prüfen; auf manuellen Auslöser bauen und hochladen, Commit-Hash als Tag“). Carlo hat entschieden: **GitLab Container Registry** des Projekts, Tag = **kurzer Commit-Hash**. Mit **(A)** markierte Punkte hat der Agent entschieden.

## Bezug
Bereitstellung/Betrieb (Story 9 „Binary und README“ ergänzt um ein Container-Image) · Komponenten: `Dockerfile`, `compose.yaml`, `.dockerignore`, `.gitlab-ci.yml` (Stufe `build`), `justfile`, `README.md`.

## Story
Als Team wollen wir vidstore als Container bauen und starten können (lokal mit einem Befehl) und auf Knopfdruck in GitLab ein Image mit dem Commit-Hash als Tag in die Registry hochladen.

## Image
- Zwei Stufen auf `python:3.13-slim` (A). Build-Stufe: `uv` (gepinnt, per pip, A: kein ghcr.io nötig), `uv sync --frozen --no-dev --no-editable` – genau die Versionen aus `uv.lock`. Laufzeit-Stufe: nur das venv, keine Quellen, kein `uv`.
- Läuft als eigener Benutzer `vidstore` (uid 10001), nicht als root.
- Standardbefehl: `vidstore serve --host 0.0.0.0 --port 3000` (im Container muss der Server auf allen Schnittstellen lauschen); jeder andere CLI-Befehl als Argument (`docker run … vidstore:local encode …`).
- `HEALTHCHECK` über `GET /api/presets`. Labels nach OCI (Titel, Beschreibung; in CI zusätzlich Revision = Commit, Quelle = Projekt-URL).
- `.dockerignore` hält Zugangsdaten (`authors.local.md`, `.env`), Git-Daten, venv, Tests, Docs, Beispiele aus dem Build-Kontext.

## Compose
- `compose.yaml` mit einem Dienst `vidstore`: `docker compose up --build`, Port **nur auf `127.0.0.1`** veröffentlicht (Sicherheitsregel aus Spec 09 gilt weiter), anderer Port über `VIDSTORE_PORT`. `init: true` (Strg+C/`docker stop` erreicht den Server), `no-new-privileges`, alle Linux-Capabilities entzogen (A).

## Pipeline
- Neue Stufe `build` nach `lint` und `test`, Job `build-image`: **nur manuell** (Knopf in der GitLab-Oberfläche), erst wenn `lint` und `test` grün sind; `allow_failure: true`, damit die Pipeline ohne Knopfdruck grün bleibt.
- Baut mit **Kaniko** (`gcr.io/kaniko-project/executor:v1.23.2-debug`) ohne privilegierten Runner (A, siehe Entscheidungen) und lädt `$CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA` hoch. Anmeldung mit den eingebauten Job-Zugangsdaten (`CI_REGISTRY_USER`/`CI_REGISTRY_PASSWORD`), keine eigenen Geheimnisse.
- Ist die Registry für das Projekt nicht eingeschaltet, bricht der Job mit klarer Meldung ab.

## Akzeptanzkriterien
1. **Given** `docker build -t vidstore:local .`, **Then** baut das Image; es läuft als `vidstore`, enthält keine Quellen, kein `uv`, keine Zugangsdatei.
2. **Given** `docker run --rm -p 127.0.0.1:3000:3000 vidstore:local`, **Then** Weboberfläche erreichbar, Upload → Encode → Decode → Download bitgenau, Health-Status `healthy`, `docker stop` beendet sauber.
3. **Given** `docker run --rm -v "$PWD:/data" -w /data vidstore:local encode …` und `decode …`, **Then** bitgenau.
4. **Given** `docker compose up --build`, **Then** erreichbar über `127.0.0.1`, **nicht** über die Netzwerkadresse des Rechners; `docker compose down` räumt auf.
5. **Given** der Build-Job läuft mit Kaniko ohne `--privileged` (lokal nachgestellt mit Test-Registry), **Then** wird das Image gebaut, hochgeladen und ist lauffähig.
6. **Given** eine Pipeline ohne Knopfdruck, **Then** läuft `build-image` nicht und die Pipeline ist trotzdem grün.

## Nicht im Scope
Mehrere Architekturen (amd64 + arm64) in einem Image, Signieren (cosign), Sicherheits-Scan des Images (Woche 8), automatisches Ausrollen, `latest`-Tag.

## Entscheidungen
| # | Entscheidung | Alternative |
|---|---|---|
| D1 | GitLab Container Registry, Tag kurzer Hash (Carlo) | JFrog Artifactory; voller Hash |
| D2 | Kaniko v1.23.2 (archiviert, keine Updates mehr) für den CI-Build (A) | Buildah (lokal getestet: scheitert ohne Privilegien an `unshare(CLONE_NEWUSER)`); Docker-in-Docker (braucht privilegierten Runner, Konfiguration unbekannt); Chainguard-Kaniko (nicht öffentlich, 403) |
| D3 | `uv` per pip im Build (A) | `ghcr.io/astral-sh/uv` (Zugriff aus CI ungewiss) |
| D4 | Port in Compose nur auf `127.0.0.1` (A) | `0.0.0.0` (im ganzen Netz erreichbar) |

## Bei der Umsetzung festgestellt
- Lokal (Docker 29.7, arm64): Image 335 MB, Build 26 s; läuft als uid 10001, keine Quellen/`uv`/Zugangsdatei im Image; Weboberfläche bitgenau (Upload → Encode → Decode → Download), Health `healthy`, `docker stop` in 0,5 s; CLI mit `-v "$PWD:/data"` bitgenau; Compose über `127.0.0.1` erreichbar, über die Netzwerkadresse nicht.
- Buildah ohne Privilegien scheitert (`unshare(CLONE_NEWUSER): Operation not permitted`), auch als root mit chroot-Isolation – die `RUN`-Schritte brauchen Benutzer-Namensräume. Chainguard-Kaniko: 403. Original-Kaniko v1.23.2: baut und lädt ohne `--privileged` hoch.
- Das Job-Skript selbst wurde lokal im Kaniko-Image mit nachgestellten CI-Variablen gegen eine Registry mit Passwort ausgeführt (für den Test nur `--insecure` ergänzt, weil die Test-Registry kein TLS hat): Registry aus → klare Meldung, falsches Passwort → `UNAUTHORIZED`, richtiges → Image mit Tag `abcd1234`, lauffähig, Labels `revision`/`source` gesetzt.
- README-Anleitungen (lokal mit uv, Docker, Compose) in einer frischen Kopie ohne `.venv`/`.git` Schritt für Schritt ausgeführt: alle funktionieren.

## Offene Fragen
- Ob die Registry für das Projekt eingeschaltet ist und der Runner Kaniko ausführen darf, zeigt erst der erste Knopfdruck in GitLab (lokal nur nachgestellt).

## Freigabe
Ausstehend (Namen + Datum): Marco Brandt: ____ · Carlo Derouaux: ____

## Änderungen nach Freigabe
| Datum | Was | Warum |
|---|---|---|
