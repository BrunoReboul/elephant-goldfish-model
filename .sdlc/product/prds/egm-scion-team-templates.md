# Product Requirements Document: EGM Scion Team Templates

## How to read this PRD
- **Prefixes**: **J-01 / J-01.2** journeys/steps; **REQ-001** requirements; **MET-01** metrics; **KILL-01** kill criteria; **GAP-01** gaps.
- **Build type**: `net-new` Scion adapter for all 9 EGM skills in `google/elephant-goldfish-model` (`74cb79c`).

## Summary and Premise Challenge
- **Summary**: Ship a drift-checked Scion adapter under `adapters/scion/templates/` with zero forked skill prose.
  - **3 lead templates**: `egm-brainstorm`, `egm-draft` (auto-launches `egm-review` in-container at Step 6.3), and `egm-review` (standalone reviews/ops).
  - **8 Goldfish workers**: `zoom-out`, `comprehension`, `design`, `implementation-readiness`, `codebase-details`, `structural`, `style`, `inventive-catalyst` (`egm-*`).
  - **1 runtime contract**: `egm-scion-runtime` with synced `resources/` (local vs. URI decided in Design).
  - **9 canonical skills**: Referenced via SHA-pinned GitHub URIs with flat direct dispatch, `--check` script, offline tests, and docs.
- **Working-Backwards Press Release**: Scion leads run EGM brainstorming, drafting with mandatory review, and standalone Goldfish reviews from one import.
  - Any lead or Goldfish can run on any Scion harness (Claude, Antigravity, Gemini, Codex) and any GCP Model Garden LLM—enabling heterogeneous panels impossible in one harness.
- **Strongest Argument Against Building**: Single-harness plugin installs work today without 11 templates, trading away per-reviewer harness/LLM diversity and container isolation; low adoption makes SHA-pin upkeep net-negative.
- **Zoom-Out Check**:
  - **Immediate gap**: Scion lacks native EGM templates.
  - **Surrounding system**: Single-harness EGM leaks `AGENTS.md`/`GEMINI.md` (#237) and locks reviewers to one CLI/model; Scion unlocks per-reviewer harness and Model Garden LLM diversity.
  - **Wider ecosystem**: Scion URI skills install one folder without `../../resources/`; `egm-scion-runtime` provides whole-plugin portability today.
- **Scope Mode**: `hold` (`USER`) — ship 11 templates, `egm-scion-runtime` + `resources/`, `--check`, offline tests, docs; exclude Scion edits, wizard, live CI, OpenSpec CLI.

## Problem and Evidence
- **Problem**: Scion teams cannot import or run EGM natively across isolated containers or heterogeneous harnesses/LLMs.
  - EGM needs whole-plugin access to `skills/`, `agents/`, `resources/formats/`, and `resources/document_standards/`.
  - All 9 skills set `disable-model-invocation: true` and assume same-host subagents and shared local paths.
  - Single-harness EGM locks all reviewers to one CLI/model, whereas Scion dispatches each agent/reviewer on any harness and GCP Model Garden LLM (`USER`).
- **Evidence**:
  1. `docs/harnesses.md` lists 12 harnesses with no Scion adapter, forbids skill forks, and warns skill-only installs break `agents/` and `resources/` reads (`INFERRED`).
  2. `team-creation/scripts/triage.sh` (`74cb79c`) flags all 9 skills `adapt` (`disable-model-invocation: true`, 5–45 host hits, 2–3 boundary hits on 7/9) plus 10 foreign `agents/*.md` (`INFERRED`).
  3. `docs/harnesses.md` #237 logs unresolved `AGENTS.md`/`GEMINI.md` leakage in Codex and Antigravity subagents (`INFERRED`).
  4. `team-creation/references/porting.md` (`pstack`, 27 URIs) logs 31 KB inline crashes, lost `/tmp` files, dropped messages, and hidden skills without a runtime contract (`INFERRED`).
- **Cost of Doing Nothing**: Teams maintain drifting `.scion/templates/` copies or stay locked to single-harness reviews.
- **Estimated Net Time Saved**: ~6–10 hours saved per team minus ~2 hours per release for SHA-pin sync (`ASSUMPTION`).

## Target Users
- **Primary Persona**: Scion CLI and Hub leads running containerized agents who want SDD and isolated, cross-harness/Model Garden Goldfish reviews (`USER`).
- **Eligible Population**:
  - `GoogleCloudPlatform/scion`: 60 git contributors, 10,502 commits, 14 platform skills including `team-creation` (`scion-frontiers/agent-team`, 27-URI `pstack`) (`INFERRED`).
  - `google/elephant-goldfish-model`: 61 git contributors, 324 commits, 776+ issues/PRs, 29 design docs, 12 harnesses (`docs/harnesses.md`, `INFERRED`).
  - Eligible: Scion projects on Claude Code, Gemini CLI, Codex, or Antigravity harness-configs (`INFERRED`).
  - Hub project counts are unexposed (`GAP-02`); initial cohort targets `>=3` projects within 60 days (`ASSUMPTION`, tested via `KILL-01` `[grilling]`).
- **Explicitly Not For**: Standalone IDE users; Scion Hub/broker source edits; `egm-in-chat`.

## Strategic Fit
- **Product Gap / Objective**: Closes `GAP-01` — no native, drift-checked EGM templates on Scion.
- **Why Now**:
  - Scion's `team-creation` standardizes SHA-pinned URIs, runtime contracts, shared-store handoffs, and four-rung verification (`INFERRED`).
  - EGM already isolates host adapters under `adapters/opencode/` and `.windsurf/` (`INFERRED`).
- **What It Displaces**: Ad-hoc `.scion/templates/` forks and single-harness EGM locked to one CLI/model instead of per-reviewer harness and GCP Model Garden LLM selection.
- **Rollout & Ownership**:
  - **Owner**: Scion Adapter Maintainer (PR author), EGM maintainer co-owner for SHA-pin releases.
  - **Phase 1 (Experimental)**: `--check` + pre-Stage-2 smoke and `../../resources/` spike.
  - **Phase 2 (Supported)**: `docs/harnesses.md` updated after live `brainstorm`, `draft`, `review`, and dogfood on >=2 harnesses.
  - **Upgrades & Rollback**: Pin tags (`vX.Y.Z`), back up `.scion/templates/` before re-importing, roll back via prior tag.

## User Journeys
### J-01: One-Time Setup of EGM in Scion
- **Today's Steps**: Copy EGM files manually, rewrite paths/subagents by hand, debug broken `../../resources/` reads.
- **Future Steps**:
  - **J-01.1**: Import 11 templates into a Scion Hub (`project`, `user`, or `global`) via `scion templates import-url` or Web UI **Load Templates** (`docs/scion.md`); no script needed.
  - **J-01.2**: Create a Scion test project (Shared workspace, Git repo, or Empty per-agent); use default `/scion-volumes/scratchpad/egm/` (or attach a shared dir) and optional `egm-models.yaml` for per-role harnesses and Model Garden LLMs.
  - **J-01.3**: Start one cheap lead (`egm-review` on `small`) with a trivial task to verify skills mount (plus probes for extra `egm-models.yaml` harnesses), inspect output, delete test agents, and log Hub/broker gaps.
- **Failure Experience**:
  - **Given** one harness fails preflight or `scratchpad` is disabled
  - **When** setup verification runs
  - **Then**
    - Broken harnesses are skipped; reviews run on the remaining working harness(es) and disclose which harness/LLM ran each reviewer.
    - Missing shared dir pauses at a gate prompting attachment before launching workers.

### J-02: Formalize an Idea with `egm-brainstorm`
- **Today's Steps**: Ideation runs in one harness/model with correlated blind spots and instruction leaks.
- **Future Steps**:
  - **J-02.1**: Create or open a Scion project, add an agent using the `egm-brainstorm` template, and enter the raw idea in the task field.
  - **J-02.2**: The main agent loads `egm-scion-runtime`, runs Q&A until readiness sign-off, writes briefs to `<store>/<program>/briefs/`, and orchestrates 7 read-only Goldfish workers across harnesses/Model Garden LLMs using pointer-only tasks.
  - **J-02.3**: The main agent collects `<store>/<program>/inbox/` reports, compiles `concepts_brief.md` (and optional RFC), and pauses via `sciontool status ask_user` (<=2000 chars).
- **Failure Experience**:
  - **Given** a worker crashes on start or drops its completion message
  - **When** `egm-brainstorm` monitors workers
  - **Then**
    - It retries once with a pointer-only task, or falls back to working harness(es) disclosing which harness/LLM ran each reviewer.
    - For dropped messages, it reads the inbox file directly or runs `scion look --full --plain` once.

### J-03: Draft and Auto-Review a Spec or PRD with `egm-draft`
- **Today's Steps**: Draft in one session, manually trigger reviews later, risking skipped review or leaked context.
- **Future Steps**:
  - **J-03.1**: Create or open a Scion project, add an agent using the `egm-draft` template, and enter `concepts_brief.md` (or notes) in the task field.
  - **J-03.2**: The main agent loads `egm-scion-runtime` and synced `resources/`, drafts section-by-section with human gates, exits drafting rules at Step 6.3, and auto-launches `egm-review` in-container (pausing at Step 2 preset gate).
  - **J-03.3**: The main agent orchestrates isolated Goldfish workers via brief/inbox files across configured harnesses/LLMs, runs `egm-review-loop`/`egm-resolve` in-context, and outputs a reviewed spec/PRD.
- **Failure Experience**:
  - **Given** a worker fails or a loop hits churn/cap
  - **When** `egm-draft` runs embedded review
  - **Then** it recovers via retry/inbox/`scion look`, discloses which harness/LLM ran each reviewer, and asks the human to resolve, accept, or revise.

### J-04: Improve an Existing Spec or PRD with Standalone `egm-review`
- **Today's Steps**: Auditing an existing doc uses single-harness setup without cross-vendor Goldfish isolation.
- **Future Steps**:
  - **J-04.1**: Create or open a Scion project, add an agent using the `egm-review` template, and enter the existing PRD/design doc (or secondary op: `drift-report`, `bootstrap`, `lite`, `resolve`, `review-loop`) in the task field.
  - **J-04.2**: The main agent runs preflight, pauses for preset selection, writes briefs to `<store>/<program>/briefs/`, and orchestrates read-only Goldfish workers across harnesses/Model Garden LLMs.
  - **J-04.3**: The main agent collects `<store>/<program>/inbox/` findings, runs `egm-resolve` in-context, discloses which harness/LLM ran each reviewer, and applies approved edits.
- **Failure Experience**:
  - **Given** zero harnesses start or an input file is unreadable
  - **When** `egm-review` preflights or dispatches
  - **Then** it halts with remediation rather than running a same-context critique.

### J-05: Maintainer Syncs Canonical Assets Without Drift
- **Today's Steps**: External Scion copies silently diverge when `agents/`, `resources/`, or `skills/` change.
- **Future Steps**:
  - **J-05.1**: Edit canonical `agents/`, `resources/`, or `skills/` and run the sync script to refresh `adapters/scion/templates/`.
  - **J-05.2**: Run pytest and `--check` (in CI) to verify schemas, zero drift, clean boundary grep, and intact existing-harness ZIPs.
  - **J-05.3**: Bump release SHA pins and `TESTING.md` evidence per `docs/scion.md`.
- **Failure Experience**:
  - **Given** templates drift, include forbidden keys, reference `/tmp`, or leak pre-merge pins
  - **When** CI runs `--check` and pytest
  - **Then** the build fails naming the exact file and violated rule.

## Functional Requirements
| Requirement ID | Description | MoSCoW Priority | Enables Steps | RICE Score |
|---|---|---|---|---|
| REQ-001 | Ship 11 importable templates under `adapters/scion/templates/` for 3 leads (`egm-brainstorm`, `egm-draft`, `egm-review`) and 8 Goldfish workers | Must | J-01.1, J-02.1, J-03.1, J-04.1 | 120 |
| REQ-002 | Reference all 9 `skills/egm*/SKILL.md` verbatim across the 3 leads via SHA-pinned GitHub URIs with zero forks | Must | J-01.1, J-02.1, J-03.1, J-04.1 | 115 |
| REQ-003 | Provide `egm-scion-runtime` defining file reads, flat Tier-2 (isolated containers) dispatch, `egm-models.yaml`, `/scion-volumes/scratchpad/egm/` across all 3 workspace types, and 2000-char gates | Must | J-01.2, J-01.3, J-02.2, J-03.2, J-04.2 | 110 |
| REQ-004 | Mirror canonical `resources/` (`execution_instructions.md`, `document_standards/*.md`, `formats/*.md`) inside `egm-scion-runtime` | Must | J-02.2, J-03.1, J-04.1 | 105 |
| REQ-005 | Wrap each Goldfish `agents/*.md` body verbatim in its worker `agents.md` with read-only intent and inbox rules | Must | J-02.2, J-03.3, J-04.2 | 100 |
| REQ-006 | Exchange briefs via `<store>/<program>/briefs/` and reports via `inbox/`, auto-launching `egm-review` in-container at `egm-draft` Step 6.3 | Must | J-02.2, J-02.3, J-03.2, J-03.3, J-04.2 | 95 |
| REQ-007 | Support per-reviewer harness and GCP Model Garden LLM selection via `egm-models.yaml`, falling back to working harness(es) and disclosing which harness/LLM ran each reviewer | Must | J-01.2, J-02.3, J-03.3, J-04.3 | 85 |
| REQ-008 | Provide a deterministic generator script with `--check` verifying `adapters/scion/templates/` matches `agents/` and `resources/` | Must | J-05.1, J-05.2 | 95 |
| REQ-009 | Enforce offline unit tests for `scion-agent.yaml` schemas, forbidden keys, boundaries, and `pack_plugin.py` non-regression | Must | J-05.2, J-05.3 | 90 |
| REQ-010 | Document Hub import, rollback tags, shared store, verification evidence, and re-sync in `docs/scion.md`, `docs/harnesses.md`, and `TESTING.md` | Must | J-01.1, J-05.3 | 80 |
| REQ-011 | Log Scion Hub/broker limits found during live verification separately from EGM defects | Should | J-01.3 | 60 |
| REQ-012 | Route `egm`, `egm-bootstrap`, `egm-drift-report`, `egm-lite`, `egm-resolve`, and `egm-review-loop` via `egm-review` | Should | J-04.1, J-04.3 | 65 |

### System Invariants
- Zero forks of canonical `skills/*/SKILL.md` under `adapters/scion/`.
- Leads flat-dispatch Goldfish workers directly (no nested `egm-synthesizer` or `egm-bootstrap-orchestrator`).
- `egm-draft` exits drafting-only rules at Step 6.3 before auto-launching `egm-review`, and pauses at Step 2's preset gate.
- Forbidden YAML keys never appear: `harness`, `harness_config`, `explicit_workspace`, `config_dir`.
- Ignored environment keys never appear: `image`, `resources`, `volumes`, `kubernetes`, `hub`, `telemetry`.
- Templates omit `home/` and `system-prompt.md`, and never declare a skill both locally and by URI.
- Shared-store files have one writer each, stay outside `openspec/` and git, and never use `/tmp`.
- `scripts/pack_plugin.py` Claude and OpenAI bundles stay byte-unaffected.

## Non-Functional Requirements
| Target | Number | Unit | Measurement |
|---|---|---|---|
| Human-gate `scion message` cap | 2000 | characters | Offline test and runtime rule; long form stays in store |
| Worker `scion start` pointer cap | 500 | characters | Template rule keeping briefs in `<store>/<program>/briefs/` |
| Offline `--check` + unit tests | 10 | seconds | Wall-clock `pytest tests/unit/test_scion.py` |
| Template config/instruction size | 4 | MiB | Scion regular-file limit, zero symlinks |
| Cross-harness live verification | 2 | harnesses | Smoke, preflight, and e2e review across >=2 configs |
| Max concurrent Goldfish workers | 8 | containers | Bounded by stage; Preset 2 or `egm-review-loop` caps spend |

## Metrics
| Metric | Type | Baseline | Target | Date | Owner & Data Source |
|---|---|---|---|---|---|
| MET-01: Verification pass rate (`--check`, smoke, preflight, e2e `brainstorm`/`draft`/`review`, dogfood on >=2 harnesses) | Readiness Gate | 0% (`INFERRED`) | 100% | 2027-02-28 | Adapter Maintainer; CI, `TESTING.md`, PR transcripts (`USER`) |
| MET-02: Skill-prose drift and existing-harness regressions | Counter-metric | 0 (`INFERRED`) | 0 | 2027-02-28 | Adapter Maintainer; CI `--check`, `pytest tests/unit/` (`USER`) |
| MET-03: Worker spawn or lost-report retry rate | Counter-metric | 0 prior; >=10-spawn spike baseline (`ASSUMPTION`) | <=5% retries | 2027-02-28 | Adapter Maintainer; `LEARNINGS.md`, `TESTING.md` (`USER`) |
| MET-04: Adopting Scion projects completing >=1 `/egm-review` without manual edits | Outcome | 0 projects (`INFERRED`) | >=3 projects | 2027-04-30 | Adapter Maintainer; `KILL-01` cohort, GitHub issue (`ASSUMPTION`) |

## Risks and Kill Criteria
- **Riskiest Assumptions**:
  1. Leads value per-reviewer harness/Model Garden diversity and isolation over single-harness EGM — **Cheapest Test**: `[grilling]` 3 Scion leads pre-Stage-2; pass: `>=2` commit to trial.
  2. Scion mounts all 9 SHA-pinned skills with `egm-scion-runtime` — **Cheapest Test**: `[prototype]` 1 cheap `egm-review` smoke agent pre-Stage-2; pass: all URI skills + runtime in `$HOME/.*/skills/*/`.
  3. Skills (`§0`) resolve `resources/` via `egm-scion-runtime` instead of `../../resources/` — **Cheapest Test**: `[prototype]` Pre-Stage-2 2-container spike; pass: `0` unresolved errors across `3` runs.
  4. Maintaining 11 templates stays low-friction — **Cheapest Test**: `[grilling]` Stage 1 Design Doc PR (`docs/designs/scion_templates.md`); pass: maintainer sign-off, `<=30` min sync.
  5. At least 2 harness-configs pass preflight — **Cheapest Test**: `[research]` Preflight before dogfooding; pass: `>=2` runnable vendors.
- **Cheapest Test Guidance**: `[grilling]` stakeholder challenge; `[prototype]` throwaway spike; `[research]` doc/preflight check.
- **Pre-Mortem**:
  - **Tigers**: Models attempt literal `../../resources/` reads; pre-merge SHA pins leak onto `main`; 7–8 containers raise token spend without Preset 2 scoping.
  - **Paper Tigers**: Eleven folders look verbose, but `--check` prevents drift.
  - **Elephants**: `AGENTS.md` gates Stage 2 behind `design-ready`, and `docs/harnesses.md` blocks supported status without live transcripts.
- **Kill Criteria**:
  - **KILL-01** (`2027-01-21`, pre-Stage-2): Smoke fails, 2-container `../../resources/` spike fails, or grilling gets `<2/3` commits → Maintainer and EGM maintainers stop before Stage 2.
  - **KILL-02** (`2027-02-28`): `MET-03 > 5%` retries in dogfood → engineering lead blocks supported status.
  - **KILL-03** (`2027-02-28`): `MET-02 != 0` → engineering lead moves port to a separate repo.
  - **KILL-04** (`2027-04-30`): `MET-04 < 2` adopting projects 60 days post-release → EGM maintainers archive or externalize `adapters/scion/`.

## Out of Scope and Trade-offs
### Non-Goals
- Modifying Scion Hub, broker, or CLI source code (log gaps via `REQ-011`).
- Forking `skills/*/SKILL.md` prose or supporting `egm-in-chat`.
- Running live Scion container tests in CI.
- Bundling `@fission-ai/openspec` CLI or an initial `egm-scion-setup` wizard.

### Trade-offs
| What We Are Doing | What We Will Not Do | Cost of Not Doing It | Reversibility |
|---|---|---|---|
| 3 leads (`egm-brainstorm`, `egm-draft`, `egm-review`) + 8 Goldfish | Monolithic lead or nested `egm-synthesizer` | Three lead wrappers synced by generator | High pre-adoption; medium after |
| Auto-launch `egm-review` in-container at `egm-draft` Step 6.3 | Spawn nested `egm-review` container | `egm-draft` mounts 4 skills, exits draft rules | High (two-way door) |
| Mirror `resources/` in `egm-scion-runtime` via `--check` | Wait for Scion plugin URIs | Mirror under `adapters/scion/` | High (drop once Scion adds roots) |
| Host under `adapters/scion/templates/` | Separate port repo | Run generator on edits | Medium (two-way with docs) |
| Manual tag import and `egm-models.yaml` docs | Automated setup wizard | More first-run steps; covered in `docs/scion.md` | High (additive) |

## Decisions and Sources
| Decision | Source |
|---|---|
| Support all 9 EGM skills via one runtime contract + templates; mandatory verification on `brainstorm`, `draft`, `review` | USER |
| Topology 3: 3 leads (`egm-brainstorm`, `egm-draft`, `egm-review`) + 8 Goldfish wrapping `agents/*.md`; no nested `egm-synthesizer` | USER |
| Auto-launch `egm-review` in `egm-draft`'s container at Step 6.3 after exiting draft rules; keep `egm-review` standalone | USER |
| 5 journeys: setup (`J-01`), `egm-brainstorm` (`J-02`), `egm-draft` + review (`J-03`), standalone `egm-review` (`J-04`), sync (`J-05`) | USER |
| Support all 3 Scion workspace types via default `/scion-volumes/scratchpad/egm/` and per-reviewer harness/Model Garden LLMs via `egm-models.yaml` | USER |
| Host under `adapters/scion/templates/` with CI `--check`; defer `egm-scion-runtime` local-vs-URI packaging to Technical Design | USER |
| Target 100% verification on >=2 harnesses, 0 drift/regressions, <=5% retries; hold scope excluding Scion edits, `egm-in-chat`, live CI, wizard, OpenSpec CLI | USER |
| Cap worker pointers at 500 chars and human-gate messages at 2000 chars per `team-creation` | DEFAULT |
| Set checkpoints: pre-Stage-2 `2027-01-21`, verification `2027-02-28`, 60-day adoption `MET-04` (`>=3`, `KILL-04` `<2` by `2027-04-30`) | ASSUMPTION |

## Open Questions and Approvals
None
- **Approved By**: Bruno Reboul (Engineering Lead) — 2026-12-31
