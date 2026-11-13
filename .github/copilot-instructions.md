# Copilot instructions (repo-wide)

Short on purpose. Details: `AGENTS.md`, `docs/architektur.md`.

- Work spec-first: read `docs/specs/<Nr>-*.md` before implementing a story. Do not implement unspecified behaviour.
- Domain logic stays pure (no web/DB access). DB access only in the repository layer, parameterised queries only.
- Money in cents/Decimal, never float.
- Do not modify tests unless explicitly asked. Never skip, disable or weaken tests, lint rules or CI.
- No new dependencies without asking; say why it is needed.
- No empty catch blocks, no swallowed errors, no secrets in code.
- Small steps; explain what changed and which assumptions you made.

## Definition of Done
Acceptance criteria proven by tests · lint+tests green with one command · both members can explain the code · rejected proposals noted · docs still correct.

Build/test/check command: TBD.

Bei jedem Schritt: Spec zuerst, Tests vor Code, `just check` grün, Docs-Checkliste aus `AGENTS.md` ("Ablauf pro Schritt") abarbeiten.
