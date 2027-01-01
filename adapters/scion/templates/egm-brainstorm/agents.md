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

- Defer model resolution & preflight mechanics to `egm-scion-runtime` §3 (worker lookup applies to `roles.<worker>` + `panels.brainstorm` / `panels.default`; `roles.egm-brainstorm` is launch-time lead config only). (Note: Task T3 will add the dedicated Preflight & Failure Recovery section right after Step 2.)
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
