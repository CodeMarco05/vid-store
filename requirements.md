# Requirements: WP057 "Software mit KI entwickeln" – Portfolio Examination

Consolidated from: `bewertungsraster.pdf`, `WP057-lecture-01…04-handout.pdf`, and the templates `steckbrief.md`, `backlog.md`, `architektur.md`, `spec.md`, `tagebuch.md`.
Source tags: **[R]** grading rubric · **[L1]–[L4]** lecture handouts · **[T]** template files.
Language note: the course materials and repo artifacts are German; artifact names and file paths below are kept as in the course.

**Core principle [L1]:** The human stays responsible for architecture, specification and acceptance. "The AI did it" is never a justification.

---

## 1. Overview and organisation

| # | Requirement | Source |
|---|---|---|
| 1.1 | Build a software product by "vibe coding" with an AI agent (GitHub Copilot in VS Code), working in **teams of two**. | L1, R |
| 1.2 | Project phase runs **weeks 4–8**; presentation with demo in **week 9**. | R, L1 |
| 1.3 | Exam is a Portfolioprüfung: **60 %** software project, **30 %** project documentation with AI reflection, **10 %** presentation with live demo. | R |
| 1.4 | The weekly exercises in weeks 1–3 are ungraded but mandatory preparation. | L1 |
| 1.5 | **Each person is graded individually** (§ 17 Abs. 1 PVO). Individual contributions must be identifiable in all three parts (see section 8). | R |
| 1.6 | Team repository lives on the **Nordakademie GitLab**. A GitHub account (with NORDAKADEMIE mail) is only needed for Copilot (via GitHub Education), not for the repo. | L1 |
| 1.7 | Each session in the project phase: short input, supervised coding workshop (~170 min), closing round (90 s per team: progress, obstacle, learning = one agent proposal deliberately **not** adopted). | L4 |
| 1.8 | The whole repository is graded at the end; the path there must stay visible in the history. Nothing is retroactively smoothed over. | R, L4 |

### Weekly plan
| Week | Topic | Project focus |
|---|---|---|
| 4 | Project start and specification | Steckbrief, backlog, architecture, running skeleton |
| 5 | Testing as a steering instrument | Tests as specification, review generated tests |
| 6 | Code review | Review by agent and by another team |
| 7 | Refactoring, documentation, large codebases | Reduce technical debt |
| 8 | Security, law, finishing | Security analysis, docs, demo preparation |
| 9 | Presentations with demo | – |

---

## 2. Deliverables and deadlines

### 2.1 Only formal submission – by the **start of week 5**, shared in Moodle [R, L4]
- [ ] Link to the repository on the Nordakademie GitLab
- [ ] `docs/steckbrief.md` – vision, core functions, scope in/out, criteria check
- [ ] `docs/architektur.md` – sketch and decision log
- [ ] Both files are **also** in the repository

### 2.2 Also in the repository by week 5 (not submitted, but basis for grading) [L4]
- [ ] `docs/backlog.md` (or GitLab issues) with stories, acceptance criteria and MVP line
- [ ] `.github/copilot-instructions.md` and a Definition of Done
- [ ] Walking skeleton that builds, tests and starts with a command documented in the README; tests green
- [ ] `docs/tagebuch.md` with first entries

### 2.3 Final state of the repository (graded)
- [ ] Working product within scope, README with run/test commands
- [ ] `docs/specs/<Nr>-<kurzname>.md` per implemented story
- [ ] Test suite, runnable with one documented command
- [ ] Security analysis (week 8) visibly reflected in the product
- [ ] Project documentation incl. personal AI reflection per person (Teil 2)
- [ ] `docs/tagebuch.md` attached as annex to the documentation
- [ ] Presentation + live demo (week 9)

No other mandatory artifacts exist [R].

---

## 3. Project idea – selection criteria

Every idea (own or suggested) must satisfy all three [L3, L4, T]:

1. **Persistent data** (e.g. SQLite).
2. **Testable domain logic:** at least **three business rules with edge cases** for which a test can be written.
3. **Runnable:** builds, tests and starts locally with **one documented command**.

Additional guidance:
- Scope must be realistic for ~5 weeks (core implementable in about two weeks) [L3].
- A lean, cleanly developed scope can score better than a large, uncontrolled one [R].
- Suggested ideas: shared group expenses; tournament/league management; grade calculator per examination regulations (PVO); household/subscription management; small issue tracker with Kanban board; flashcards with spaced repetition.
- **Warning:** the flashcard app ("Kartei", Leitner) is the lecture's running example. Merely rebuilding it makes few own decisions and is expected to be graded about average (~3.0) for specification, architecture and decisions against the AI. Add own accents [L3].
- Own idea may be developed with the agent (prompt: five ideas with persistent data and ≥3 testable rules), but the decision is the team's. Agree briefly with the lecturer [L4].

---

## 4. Part 1 – Software project (60 %) [R]

### 4.1 Specification quality (20 % of Part 1)
- Steckbrief and backlog from week 4 are **actually implemented**.
- Requirements are formulated **from the user's perspective** and are traceable.

**Steckbrief (`docs/steckbrief.md`)** must contain [T, L4]:
- Team names and date ("Stand")
- **Vision:** "For <target group> who <problem>, <name> is a <type of application> that <central benefit>."
- Target group and usage scenario (2–4 sentences)
- **3–5 core functions**, phrased from the users' view
- **Scope table:** in / deliberately out (the "out" list is at least as important)
- **Criteria check:** persistent data · ≥3 testable business rules with edge cases · runnable (build/test/start documented)
- Risks and open questions
- Change log (what changed versus the first version, and why – updated during the project)

**Backlog (`docs/backlog.md`)** must contain [T, L2, L4]:
- Ordered list; top = implemented first (the order is a decision)
- Each story: "As <role> I want <function> so that <benefit>"
- **Vertically sliced** stories (through all necessary layers), each with **2–3 testable acceptance criteria**
- **Story 0 = Walking Skeleton**
- A **MVP line**: everything above must be done by week 8, everything below only if time remains
- Once a spec file exists, acceptance criteria move there; backlog keeps the story plus a link (each criterion lives in exactly one place)
- The agent may propose stories/criteria; ordering, cutting and deleting is the team's job

**Spec file per story (`docs/specs/<Nr>-<kurzname>.md`)** [T, L2, L4]:
- Created **before** the agent implements the story; the agent may draft it and ask questions, **the team approves it**
- Sections: reference (backlog entry, core function, affected components) · story · inputs/outputs · acceptance criteria · edge cases (each with expected behaviour) · out of scope · open questions · approval (names + date) · post-approval changes (date, what, why)
- A spec with open questions is **not approved**
- Acceptance criteria are verifiable (Given–When–Then; "could a third party decide without asking?"), and each becomes at least one test from week 5
- Behaviour changes start in the spec: change spec → approve → tests → code
- Optional: non-functional requirements (e.g. abuse protection, logging, data protection), accessibility criteria for UI

### 4.2 Architecture and code quality (25 %)
- Architecture sketch is **followed, or deviations are justified**.
- Code is readable and sensibly structured – not just "it works".

**Architecture (`docs/architektur.md`)** must contain [T, L4]:
- Sketch (Mermaid diagram): components, dependencies, data storage, external interfaces (if any)
- **Technology stack table:** language, framework, database, tests, linter/formatter
- **Decision log:** one row per important decision (date, decision, rationale, alternative such as an agent proposal). Rejected agent proposals **explicitly belong in it**.
- Optional: ADRs under `docs/adr/NNN-*.md` (context, decision, rejected alternatives, consequences; superseded by new ADRs, not overwritten)

**Code-level rules (examples from lectures, to be adapted to own stack)** [L2, L3, L4]:
- Domain logic independent of web and DB access (pure, easily testable)
- DB access only in the repository layer; parameterised queries only
- No new dependencies without discussion
- Error handling: no empty/blanket catch blocks, no swallowed errors; special cases are decided and visible (no `orElse(null)` fixes)
- Descriptive, conventional identifiers
- Optional but recommended: turn one architecture rule into an automatic test/lint step (ArchUnit, import-linter, dependency-cruiser, NetArchTest), with an error message naming the rule and the fix
- Money as exact amounts (cents/Decimal), never float

### 4.3 Test quality (20 %)
- Tests cover **core logic and edge cases**, not only the happy path.
- Test suite runs with **one documented command**.

Rules [L3, L4]:
- Every acceptance criterion → at least one test; boundary values on both sides; invalid and empty inputs; expected errors
- Use equivalence classes and boundary-value analysis; ask the agent for the list of test cases first and review it
- Avoid weak generated tests: mirror tests (same logic as production code), tautological assertions (`assertNotNull`), mocks that dictate the result, happy-path-only
- Tests encode the spec; **test files are not changed by the agent** without an explicit task. Humans change tests when the spec changes
- TDD loop where useful: Red (test fails) → Green (agent makes it pass, without touching tests) → Refactor (all green)
- Watch for agent tricks: modified/skipped/deleted tests, hard-coded expected test values, over-large steps
- Optional: mutation testing (PIT, mutmut, Stryker), property-based testing (jqwik, Hypothesis, fast-check, FsCheck)

### 4.4 Functional scope relative to scope (20 %)
- Walking skeleton from week 4 is **grown into a coherent product** – no scope creep, no fragments.
- All stories above the MVP line are finished by week 8; stories are small, vertical, runnable and tested after each step.
- Walking skeleton = thinnest slice touching every component once (e.g. page → web layer → DB → display), built/tested/started with one command from day one.
- Work in small, reviewed steps – do **not** generate more than the pair can review and explain.

### 4.5 Security and licence awareness (15 %)
- The **security analysis from week 8 is visibly reflected in the product**, not merely documented.

Items to cover [L3, L4 context; week 8 content itself not yet in the handouts]:
- Injection (SQL, shell, HTML) → parameterised queries, output escaping
- No credentials/secrets in code or repo; no `.env` in the working directory exposed to the agent
- Input validation: length, format, value range
- No invented, outdated or hallucinated packages; check every new dependency (exists? needed? current? licence?)
- No overly generous error messages (no stack traces to users)
- Three review layers: self-review (agent as targeted security reviewer) · review by second person/MR · automated checks (SAST, dependency audit, secret scan; e.g. Semgrep, Gitleaks, pip-audit, npm audit, SpotBugs/FindSecBugs)
- Agent as attack surface: prompt injection; "lethal trifecta" (sensitive data + untrusted content + outbound communication) – minimise tools, least privilege, no blind confirmation of commands, isolated environment
- Licence awareness: licences of dependencies and generated code documented/checked (**week 8 – details to be confirmed when the handout is available**)

### 4.6 Technical baseline for the repository [L4]
```
README.md                      # run/test commands + Definition of Done
AGENTS.md                      # optional: tool-independent build/test/structure
docs/
  steckbrief.md  backlog.md  architektur.md  tagebuch.md
  specs/<Nr>-<kurzname>.md
  adr/                         # optional
.github/
  copilot-instructions.md      # repo-wide rules for the agent
  instructions/*.instructions.md  # optional, path-specific (applyTo)
  skills/*/SKILL.md            # optional
.gitlab-ci.yml                 # lint + tests on every push (recommended)
src/   tests/
```
- **One check command** (lint + compile + tests, same locally and in CI), documented in README and instructions.
- CI (GitLab): stages `lint` and `test` on every push; JUnit report visible in merge requests. Understand every line of the pipeline file.
- Never weaken checks to get green (`@Disabled`, `# noqa`, `skipTests`, `allow_failure`, lowered coverage, loosened lint rules). Changes to check configuration/pipeline always get reviewed.
- Instructions file kept short; no contradictions; path-specific rules for details.
- Instructions steer softly – **hard rules need automatic checks**.

### 4.7 Definition of Done (put in README and, in essence, in instructions) [L4]
A story is done when:
- [ ] All acceptance criteria are met and proven by tests
- [ ] Linter and tests are green – locally with one command, and in CI if used
- [ ] Both team members have read the code and can explain it
- [ ] Rejected or adjusted agent proposals are noted
- [ ] Steckbrief, backlog and architecture are still correct or have been updated

### 4.8 Review discipline for every agent change [L3]
1. Read the diff, don't only try the result – which files changed?
2. Test files first: added, deleted or weakened?
3. Check dependencies: new packages – exist, needed, current?
4. Go through error classes: invented/outdated APIs, missing edge cases, silent assumptions, ignored existing code, swallowed errors, adapted tests
5. Check against the spec: does it do what was asked – no more, no less?
- Run generated code; "looks right" is not a quality criterion. Verify fast-changing APIs against current documentation (knowledge cutoff).
- Week 6: review by agent **and by another team**.

---

## 5. Working method with the agent (course-mandated process)

- Follow the lifecycle: Requirement (clarify, structure) → Design (compare, challenge) → Code → Review → Test → Security [L1].
- Use the **right mode** per task: code completion (small local steps), chat (explain/compare/clarify), agent mode (clearly specified multi-step tasks) [L1].
- **Clarify before building:** in chat, let the agent ask up to ten questions about target group, functions, business rules, scope; no technology or solution yet. Then let it check the Steckbrief against the criteria [L4].
- Architecture: let the agent name two alternatives and the three biggest risks; the team decides [L4].
- **Spec-driven:** spec and tests come before generated code; the spec decides what is correct when a test fails – do not just re-prompt [L2].
- **Decompose** work into small, individually verifiable steps; slice vertically along stories, not horizontally by layer [L2].
- Manage context actively: only relevant files, restart long sessions on topic change, restate important decisions, keep repo-wide instructions short [L1, L2].
- Choose the model per task (fast/cheap for small steps; more capable for architecture/complex debugging) and record it [L2, T].
- Prototypes (HTML mockups) are throwaway; the spec stays [L2].
- Be aware of risks: automation bias, skill loss, false reproducibility (non-determinism), outdated knowledge, diffusion of responsibility [L1].
- Do not generate more than you can review [L3].

---

## 6. Part 2 – Project documentation with AI reflection (30 %) [R]

Project diary `docs/tagebuch.md` is an **annex**, not a separate part; it is the evidence for these criteria.

| Criterion | Weight (of Part 2) | What is required |
|---|---|---|
| Traceability of iterations | 30 % | Diary kept **continuously** (visible in Git history); progress from week 4 to 8 can be reconstructed from diary + history |
| Handling of agent proposals | 25 % | Concrete diary examples where a proposal was checked, adapted or rejected, with reasoning **and commit reference**. Reasoning matters, not smoothness; a detected and corrected agent mistake counts positively |
| Own decisions against the AI | 25 % | **At least one** architecture or design decision deliberately taken against an agent proposal, with justification |
| Depth of reflection (ethics, limits) | 20 % | Goes beyond "worked well"; names concrete limits and risks from **your own project** |

### Diary rules (`docs/tagebuch.md`) [T, L4]
- Header with team and project name; grouped by week
- **2–3 entries per week**, written continuously (not at the end); entries are never retroactively polished
- Every entry names its **author** (both partners write entries)
- Entry fields: date + short title · **author** · story and commit hash/MR link · what was given to the agent (task, spec, context files/instructions, mode, model; prompt shortened or linked) · result (what worked/what not) · **decision: adopted / adapted / rejected – and why**, and how you noticed (test, review, reading code) · next time (optional)
- Architecture decisions also go in the decision log in `docs/architektur.md`; the diary then just refers to it

### Documentation rules
- Sections are marked with their **author**.
- The **AI-use reflection is written by each person individually**.

---

## 7. Part 3 – Presentation with demo (10 %) [R]

| Criterion | Weight (of Part 3) | What is required |
|---|---|---|
| Live demo works and shows the core benefit | 50 % | Running application; **slides are no substitute** |
| Comprehensible explanation of decisions and AI use | 50 % | Essential decisions and the agent's role are explained clearly |

- **Each person presents their own part, at least 5 minutes** (§ 13 Abs. 1 lit. e PVO).
- Demo environment prepared and tested in advance (week 8 "demo" preparation).

---

## 8. Individual attributability (applies to all parts) [R]

| Area | Requirement |
|---|---|
| Git history | Each person commits **under their own name**. When working on one machine, mark the partner with a `Co-authored-by:` line in the commit |
| Project diary | Each entry names its author |
| Documentation | Sections carry authorship; AI reflection written per person |
| Presentation | Each person presents their own part (≥ 5 min) |

Contributions that cannot be assigned to one person are credited to both. Different grades within a pair are possible.
Commit messages should follow the agreed convention (the lecture examples use German, imperative, or Conventional Commits `type: description`) [L2].

---

## 9. Grading mechanics [R]
- Each criterion graded directly with a grade per § 17 Abs. 2 PVO: 1.0–5.0 in steps of 0.3 (0.7, 4.3, 4.7, 5.3 do not exist).
- Part grade = weighted average of its criteria; final grade = weighted average of the three parts; final grade **rounded down** to one decimal (§ 17 Abs. 4 PVO).
- Individual parts need not be passed on their own; the final grade is decisive (§ 13 Abs. 1 lit. j PVO).

| Part | Criterion | Weight within part |
|---|---|---|
| 1 | Specification quality | 20 % |
| 1 | Architecture and code quality | 25 % |
| 1 | Test quality | 20 % |
| 1 | Functional scope relative to scope | 20 % |
| 1 | Security and licence awareness | 15 % |
| 2 | Traceability of iterations | 30 % |
| 2 | Handling of agent proposals | 25 % |
| 2 | Own decisions against the AI | 25 % |
| 2 | Depth of reflection | 20 % |
| 3 | Live demo | 50 % |
| 3 | Decisions and AI-use explanation | 50 % |

---

## 10. Setup prerequisites [L1]
- Own laptop with VS Code and a configured development environment (JDK / Python / Node.js / .NET SDK) for one of: Java, Python, TypeScript, C#
- GitHub account with NORDAKADEMIE e-mail; Copilot enabled through GitHub Education; Copilot extension installed and logged in (completion and chat verified)
- Access to the Nordakademie GitLab for the team repo

---

## 11. Open points and assumptions (to resolve)
- [ ] **Project idea not yet chosen** – all templates are still empty placeholders (`<Projektname>`, `<Name 1>`…). Must be decided and agreed with the lecturer in week 4.
- [ ] Team members' names and tech stack (language/framework/DB) undecided.
- [ ] **Week 8 content** (security analysis, licensing, legal topics, finishing) is only referenced in the available handouts – requirements above for security/licence are derived from week 3 and the rubric; re-check against the week-8 handout.
- [ ] Weeks 5–7 handouts are not available; the topics (tests as specification, code review incl. other team, refactoring/documentation/large codebases) are taken from the schedule.
- [ ] Exact submission date/time for "start of week 5" is not stated – check Moodle.
- [ ] Spec/backlog/architecture templates are also provided in Moodle (week 4); the local `.md` files are the working copies.
- [ ] Whether CI (`.gitlab-ci.yml`) is required: the lecture says "if you use one", but the criteria "tests run with one documented command" and the Walking-Skeleton "pipeline green" item in the backlog template suggest setting it up.
