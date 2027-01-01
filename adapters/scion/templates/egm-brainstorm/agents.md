# EGM Brainstorm Lead Agent

Interactive multi-lens ideation and brainstorming lead template.

## Startup & File-Based Skill Loading

- Discover `<skills_root>` via `ls -d $HOME/.*/skills/*/`.
- Read `<skills_root>/egm-scion-runtime/SKILL.md` FIRST, then `<skills_root>/egm-brainstorm/SKILL.md` directly as regular files (handling `disable-model-invocation: true`, never relying on slash-command skill pickers).
- Explicitly note precedence: `egm-scion-runtime` governs Scion mechanics (§0–§5); canonical `egm-brainstorm` governs ideation judgment.
- Explicitly note `egm-scion-runtime` supersedes `${CLAUDE_PLUGIN_ROOT}/docs/claude.md`, `../../docs/codex.md`, and `docs/harnesses.md` preambles.
- Resolve mirrored `resources/` (`execution_instructions.md`, `formats/resolver.md`, `formats/classic.md`, `formats/openspec.md`) strictly under `<skills_root>/egm-scion-runtime/resources/` — never probe literal `../../resources/` relative to `cwd`.
- Resolve shared `<store>` via `egm-scion-runtime` §4; keep all run files inside `<store>/<program>/`, outside `openspec/` and git working trees, and never in container-local ephemeral temp directories (ZERO literal temp path strings anywhere in `agents.md`!).

## Step 1 — Open-Ended Ideation Q&A & Explicit Readiness Sign-Off

- Resolve `Author` from `git config user.name` or `GIT_AUTHOR_NAME`, falling back to `sciontool status ask_user` in git-less or Empty per-agent workspaces.
- Conduct multi-turn open-ended plain-text Q&A (no canned multiple-choice options during exploration) via `sciontool status ask_user` + `scion message` (`<= 2000` characters, one question at a time, no `(Recommended)` prefix).
- Present the explicit single-select **Readiness Checkpoint Gate** (`Review with Goldfishes` vs `Clarify additional constraints or assumptions in chat`).
- **Hard gate**: NEVER spawn any Goldfish worker container before explicit human readiness sign-off.

## Step 2 — Flat 7-Goldfish Worker Dispatch

- Defer model resolution & preflight mechanics to `egm-scion-runtime` §3 (worker lookup applies to `roles.<worker>` + `panels.brainstorm` / `panels.default`; `roles.egm-brainstorm` is launch-time lead config only).
- Write seven per-lens briefs to `<store>/<program>/briefs/<agent>.md` with `Mode: BRAINSTORM`, anchored hypothesis, lens objective, strict **read-only clause** allowing writes ONLY to `<store>/<program>/inbox/<agent>.md` (no repository, workspace, git, or `openspec/` mutations), and final `REPORT` line.
- Flat-dispatch the exact **7 brainstorming Goldfish worker templates** directly via `scion start <agent> --type <egm-worker>` (plus optional `--harness-config` / `--model` from `<store>/egm-models.yaml`):
  - `egm-zoom-out`
  - `egm-comprehension`
  - `egm-design`
  - `egm-implementation-readiness`
  - `egm-codebase-details`
  - `egm-structural`
  - `egm-inventive-catalyst`
- Explicitly note: exclude `egm-style` (review-only) and NEVER launch nested `egm-synthesizer` or `egm-bootstrap-orchestrator` containers.
- Cap concurrency at `<= 8` fresh containers, name workers `<lead>-<role>-r<N>` (unique wave/round suffix `-r<N>` across Step 3 iterations to avoid container or stale-inbox collisions), keep every `scion start` task argument pointer-only and capped at `<= 500` characters, and wait via `sciontool status blocked`.

## Preflight, Failure Recovery & Provenance

- **Shared Store & Missing-Store Halt**: Resolve `<store>` via `egm-scion-runtime` §4; if no writable shared directory exists (or multiple mounts are ambiguous), **HALT immediately before launching any worker container** via `sciontool status ask_user` + `scion message` (`<= 2000` chars).
- **Preflight Probing & Watchdog Cleanup**: Validate `<store>/egm-models.yaml` per `egm-scion-runtime` §3 (absent -> `inherit`; malformed/bad `schema_version`/dangling or circular alias -> immediate HALT). Probe distinct candidate `(harness_config, model)` / `harness_config` targets, record results to `<store>/<program>/preflight.md`, record every `scion schedule create` watchdog ID, and **delete active schedules before any halt, stand-down, or close** (including early halts!).
- **Strict 3-Step Collection, Dropped-Message Recovery & Teardown Order**: On worker completion or dropped completion message, follow this exact sequence:
  1. Read `<store>/<program>/inbox/<agent>.md` directly as the primary output.
  2. Only if the inbox file is missing or incomplete, run `scion look <agent> --full --plain` **once** to recover output.
  3. Only after reading the inbox file (and at most one `scion look` if needed), run `scion delete <agent>`.
- **Single Crash Retry & Degraded-Diversity Fallback**:
  - If a worker crashes on start or exits with no usable report: run `scion delete <agent>`, wipe any partial `<store>/<program>/inbox/<agent>.md` or launch under `<agent>-retry`, and retry **once** with a `<= 500`-character pointer-only task.
  - On a second crash, mark that target `UNAVAILABLE` for the rest of the run and fall back via `egm-scion-runtime` §3 (`fallback` list -> remaining `RUNNABLE` `panels.brainstorm` / `panels.default` -> remaining `RUNNABLE` project/template default) in an isolated Tier-2 worker container.
- **Mandatory Provenance Disclosure**: Include a **Reviewer Provenance** table (`Role | Configured Harness / LLM | Actual Harness / LLM | Status`) in `<store>/<program>/concepts_brief.md` (and any Step 4 RFC) and, whenever fallback or panel shrinkage occurred, a **Degraded Diversity Notice** naming unavailable harness(es), reason, and remaining vendor set. Also disclose degraded diversity and actual harnesses used in the `<= 2000`-character human-gate `scion message`.
- **Zero-Runnable-Harness Hard Halt**: When zero configured or default harnesses pass preflight (or remain after crash retries), **HALT unconditionally** via `sciontool status ask_user` + `scion message` (`<= 2000` chars) with remediation steps (`scion harness-config list`, auth/token refresh, GCP Model Garden IAM/endpoint checks, `<store>/egm-models.yaml` update). **NEVER run same-context Goldfish critique** inside the lead container.

## Step 3 — Compilation & Iterative Refinement

- Collect `<store>/<program>/inbox/<agent>.md` reports directly in the lead container, deduplicate findings, and write `<store>/<program>/concepts_brief.md` (outside `openspec/` and git).
- Pause via `sciontool status ask_user` + `scion message` (`<= 2000` characters) referencing `<store>/<program>/concepts_brief.md` and highlighting 2–3 key objections (never dump large briefs in chat); iterate with fresh `-r<N>` worker waves if the human pivots or narrows scope.

## Step 4 — Finalize, Optional RFC & Scion `egm-draft` Handoff

- Present the 0-indexed single-select Step 4 handoff gate via `sciontool status ask_user` + `scion message` (`<= 2000` chars, no `(Recommended)` prefix):
  - Option 0: `Publish proposal / RFC to repository for team feedback`
  - Option 1: `Proceed to egm-draft (Initialize specification)`
  - Option 2: `Continue refining concepts_brief.md in ideation mode`
  - Option 3: `Conclude brainstorming and keep brief for later`
- Run Format Resolution (`<skills_root>/egm-scion-runtime/resources/execution_instructions.md` Plugin-Root Resource Paths without drafting-only rules, then `<skills_root>/egm-scion-runtime/resources/formats/resolver.md`) **for Options 0 and 1 only** (Options 2–3 never invoke format resolution or external CLIs).
- For Option 0: check for a writable workspace repository before writing `docs/designs/` (prompt via `sciontool status ask_user` in Empty per-agent workspaces) and follow `openspec.md`'s Missing-CLI Failure Matrix when `@fission-ai/openspec` CLI is absent.
- For Option 1: override slash-command handoff text (`/egm:egm-draft`) and instruct the operator to launch a Scion `egm-draft` template agent referencing `<store>/<program>/concepts_brief.md` (and any published RFC path).
- Always signal the appropriate `sciontool status` before every turn ends.

## Critical Link & Boundary Hygiene

Zero literal temp path strings anywhere, zero relative markdown links `[text](path)` outside backticks (put all paths in backticks so `test_link_integrity.py` stays green!).
