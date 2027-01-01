---
name: egm-scion-runtime
license: Apache-2.0
description: >-
  How Elephant-Goldfish Model (EGM) host primitives, mirrored resources,
  Goldfish worker delegation, shared-store resolution, and human gates map
  onto Scion. Read this before any other EGM skill inside a Scion container.
---

# EGM on Scion

When a canonical EGM skill and this contract disagree about *mechanics* (paths,
subagent dispatch, model config, human gates, schedules, or shared storage),
`egm-scion-runtime` wins. When they disagree about *judgment* (Plain English,
adversarial rigor, evaluation criteria, or Goldfish isolation principles), the
canonical EGM skill wins.

---

## 0. Skills and Mirrored Resources Are Files

Canonical EGM skills set `disable-model-invocation: true`, which hides them from
harness slash-command skill pickers. Treat every skill and mirrored resource as
a regular file inside the mounted skills directory:

1. **Discover `<skills_root>` directly**: Run `ls -d $HOME/.*/skills/*/` to
   locate `<skills_root>` (the parent directory containing `egm-scion-runtime/`
   and each mounted `egm-*/` skill folder). Open
   `<skills_root>/<skill>/SKILL.md` with your file-reading tool instead of
   invoking a harness skill tool.
2. **Resolve mirrored `resources/` files**: Scion installs each URI skill as a
   standalone folder without parent repository directories. Redirect every
   `../../resources/<path>`, `${CLAUDE_PLUGIN_ROOT}/resources/<path>`, and
   `~/.gemini/config/plugins/egm/resources/<path>` lookup to
   `<skills_root>/egm-scion-runtime/resources/<path>`:

| Canonical Lookup | Scion Mirrored File |
|---|---|
| `../../resources/execution_instructions.md` | `<skills_root>/egm-scion-runtime/resources/execution_instructions.md` |
| `../../resources/document_standards/feature-spec-standard.md` | `<skills_root>/egm-scion-runtime/resources/document_standards/feature-spec-standard.md` |
| `../../resources/document_standards/heilmeier-standard.md` | `<skills_root>/egm-scion-runtime/resources/document_standards/heilmeier-standard.md` |
| `../../resources/document_standards/implementation-readiness-standard.md` | `<skills_root>/egm-scion-runtime/resources/document_standards/implementation-readiness-standard.md` |
| `../../resources/document_standards/re-implementation-standard.md` | `<skills_root>/egm-scion-runtime/resources/document_standards/re-implementation-standard.md` |
| `../../resources/document_standards/zoom-out-standard.md` | `<skills_root>/egm-scion-runtime/resources/document_standards/zoom-out-standard.md` |
| `../../resources/formats/classic.md` | `<skills_root>/egm-scion-runtime/resources/formats/classic.md` |
| `../../resources/formats/openspec.md` | `<skills_root>/egm-scion-runtime/resources/formats/openspec.md` |
| `../../resources/formats/resolver.md` | `<skills_root>/egm-scion-runtime/resources/formats/resolver.md` |

3. **Resolve cross-skill references**: Whenever a canonical skill or mirrored
   resource references `../../skills/<skill>/...` or
   `skills/<skill>/references/...` (including
   `../../skills/egm-draft/references/design_doc.md` referenced by mirrored
   `classic.md` and `openspec.md`), resolve it to
   `<skills_root>/<skill>/...` — never relative to
   `egm-scion-runtime/resources/formats/`.
4. **Prohibited probes and waived docs links**: Never probe literal
   `../../resources/` relative to `cwd` and never substitute workspace files
   with similar names for mirrored resources. Missing `../docs/*.md` or
   `../../docs/*.md` links inside canonical skills or mirrored `resources/`
   (`execution_instructions.md`, `classic.md`, `openspec.md`) do not block Scion
   execution because `egm-scion-runtime` supersedes single-host guides.

---

## 1. Flat Tier-2 Delegation (Goldfish Isolation)

Leads always flat-dispatch isolated Tier-2 Goldfish worker containers directly.
Each worker starts in a fresh container with zero lead conversation history.

- **Ban on nested orchestrators**: Never launch nested `egm-synthesizer` or
  `egm-bootstrap-orchestrator` containers. The lead performs coordination,
  consolidation, and artifact writing directly.
- **1:1 Goldfish worker template table**:

| Canonical Persona (`agents/*.md`) | Scion Worker Template |
|---|---|
| `agents/zoom_out.md` | `egm-zoom-out` |
| `agents/comprehension.md` | `egm-comprehension` |
| `agents/design_critic.md` | `egm-design` |
| `agents/implementation_readiness.md` | `egm-implementation-readiness` |
| `agents/codebase_details.md` | `egm-codebase-details` |
| `agents/structural.md` | `egm-structural` |
| `agents/style.md` | `egm-style` |
| `agents/inventive_catalyst.md` | `egm-inventive-catalyst` |

- **Concurrency, naming, and fresh containers**: Cap concurrent worker
  containers at `<= 8`. Scope every run under `<program>` and name each worker
  `<lead>-<role>-<unit>` using one fresh container per unit (never reuse or
  resume a worker container across units or rounds).
- **Brief file and pointer-only start task**: Write the full worker prompt
  into `<store>/<program>/briefs/<agent>.md`, including:
  - A strict **read-only clause** allowing writes ONLY to that worker's own
    inbox file `<store>/<program>/inbox/<agent>.md` (no workspace or source
    edits).
  - A final **REPORT** line instructing the worker to write its complete
    report to `<store>/<program>/inbox/<agent>.md`, notify `@<lead>` via
    `scion message`, and signal completion.
  - Keep the `scion start` task argument pointer-only and capped at `<= 500`
    characters (pointing to `<store>/<program>/briefs/<agent>.md` and
    `<store>/<program>/inbox/<agent>.md`).
- **Wait and strict teardown / recovery order**:
  - Wait for worker completion via `sciontool status blocked` — never busy-poll.
  - On wake or completion, follow this strict 3-step sequence:
    1. Read `<store>/<program>/inbox/<agent>.md` as the primary output.
    2. Only if the inbox file is absent or incomplete, run
       `scion look <agent> --full --plain` **once** to recover output.
    3. Only after reading the inbox file (and at most one `scion look` if
       needed), run `scion delete <agent>`.
- **Crash retry isolation**: If a worker crashes at start or exits with no
  usable report, first run `scion delete <agent>`, then either wipe any
  partial `<store>/<program>/inbox/<agent>.md` or launch under
  `<agent>-retry`, and retry **once** with a `<= 500`-character pointer-only
  task. On a second failure, mark that reviewer unavailable per §3.

---

## 2. Host Primitive Mapping

| Canonical EGM Primitive | Scion Mechanism & Lifecycle |
|---|---|
| `invoke_subagent` / `Agent` / `spawn_agent` | Flat `scion start <agent> --type <egm-worker>` with `<= 500`-char pointer to `<store>/<program>/briefs/<agent>.md` (§1) |
| `egm-synthesizer` / `egm-bootstrap-orchestrator` | **Forbidden** as nested containers; lead runs consolidation and coordination directly |
| Per-call model override | Resolved via `<store>/egm-models.yaml` (§3) at `scion start` |
| `ask_question` / `AskUserQuestion` | `sciontool status ask_user` + `scion message` (`<= 2000` chars, §5) |
| Wait / wake / loops | `sciontool status blocked` for worker events; for external timers, `scion schedule create`, recording every schedule ID and deleting it at stand-down and close |
| Scratch / artifact directory | `<store>/<program>/` for run briefs, inbox reports, and stage scratch reports (§4); deliverable artifacts follow active Format Module write boundaries |
| Slash commands (`/egm-*`) | Read `<skills_root>/<skill>/SKILL.md` directly (§0); do not rely on slash-command dispatch |
| Transcripts / audit trail | Check in order: `(0)` own harness log, `(1)` trail file in `<store>/<program>/`, `(2)` `scion conversation`, `(3)` `scion look`; always name the source used |
| Read-only reviewer intent | Enforced via brief read-only clause carving out only `<store>/<program>/inbox/<agent>.md` (§1) |
| MCP servers | Do not assume host IDE MCP servers; rely on Scion CLI, filesystem, and explicit project mounts |
| `egm-draft` Step 6.3 handoff to `egm-review` | Before reading `<skills_root>/egm-review/SKILL.md` in-container at Step 6.3, explicitly announce exiting `Drafting-Only Execution Rules` (from `execution_instructions.md`), enter review mode, and pause at `egm-review` Step 2's preset gate |

---

## 3. Model and Harness Configuration (`egm-models.yaml`)
- **Roles-Not-Models Dispatch**: When dispatching Tier-2 Goldfish workers via `scion start <agent> --type <egm-worker> --harness-config <harness_config> --model <model>`, omitting `--harness-config` and `--model` when resolved to `inherit` (or omitting `--model` when `model` is omitted), applying Scion project and template defaults. Supported Scion harnesses (`claude`, `gemini`, `codex`, `antigravity`, or registered custom harness-configs) and GCP Model Garden LLM identifiers (syntax depends on target harness-config). The lead reads `<store>/egm-models.yaml` (falling back to Scion project/template defaults when absent). Never create per-model template forks; map role names directly onto registered Scion harness-configs.
- **Schema & Resolution Precedence**:
   - Allowed top-level keys: `schema_version: "1"`, `defaults`, `roles`, `panels` (rejecting unknown keys / `additionalProperties: false` at top level and inside specs).
   - Exact shapes:
     - `defaults`: `"inherit"` or `roleSpec` (`{ harness_config, model?, fallback? }`)
     - `roles.<role>`: `"inherit"`, alias string to another key under `roles`, or `roleSpec` (`{ harness_config, model?, fallback? }`)
     - `fallback`: non-empty array of `{ harness_config, model? }` objects
     - `panels.<name>`: non-empty array of `harness_config` strings or `{ harness_config, model? }` objects
     - Active-panel lookup precedence: `panels.<lead>` -> `panels.default`.
   1. **Absent Config**: If `<store>/egm-models.yaml` does not exist, every role resolves to `inherit` (omitting `--harness-config` and `--model`, applying Scion project and template defaults; preflight probing still applies).
  2. **Validation & Malformed Handling**: If `<store>/egm-models.yaml` is malformed, has an unsupported `schema_version` (anything other than `"1"`), contains a dangling role alias, or contains a circular alias chain, the lead must **HALT immediately** with an actionable validation error naming `<store>/egm-models.yaml` and the offending key. Unreferenced non-alias keys under `roles:` trigger a warning in the compiled `Reviewer Provenance` table.
  3. **3-Tier Resolution Order**: `roles.<role>` (following aliases recursively with visited-set cycle detection and unreferenced-key warning in `Reviewer Provenance`) → `defaults` → `inherit`.\n
- **Preflight Protocol ("listed is not runnable")**:
  - **Probe Scope**: Before dispatching workers, collect distinct candidate targets across active roles and active panel (`scion harness-config list` only lists registered names and does not prove runnability). Probe each unique `harness_config`, and when a role configures an explicit non-alias `model` (such as a GCP Model Garden ID), probe that unique `(harness_config, model)` pair so invalid Model Garden IDs, Vertex IAM errors, or region quotas are caught before panel dispatch.
  - **Probe Execution**: Name each probe `<lead>-preflight-<target>` where `<target>` is slugified to lowercase `[a-z0-9-]` (replacing `/`, `@`, `.`, and other non-alphanumeric characters with `-` and stripping `..`), writing `OK` to `<store>/<program>/inbox/<probe>.md`, bounded by a `scion schedule create` watchdog timer (deleted immediately on probe completion or timeout so hung interactive-auth probes do not deadlock `sciontool status blocked`), and running `scion delete <probe>`.
  - **Persistence**: Record probe outcomes (`RUNNABLE` vs `UNAVAILABLE` + failure reason) via lead-only sequential writes to `<store>/<program>/preflight.md` (never mutating `<store>/egm-models.yaml` or `<store>/` root).
  - **Crash Escalation**: Integrate §1 double-crash handling: after 1 retry (`scion delete <agent>`, wipe partial inbox or `<agent>-retry`, `<= 500`-char pointer task), a second start crash marks that `(harness_config, model)` / `harness_config` `UNAVAILABLE` for the rest of the run.
- **Degraded diversity Fallback & Mandatory Provenance Disclosure**:
  - **Fallback Chain**: Skip `UNAVAILABLE` targets (deduplicating already-failed entries); fall back via (1) role `fallback` list (`{ harness_config, model? }` objects), (2) remaining `RUNNABLE` entries in active `panels`, or (3) remaining `RUNNABLE` project/template default (always dispatched in an isolated Tier-2 worker container).
  - **Reviewer-Loop Compatibility**: A reviewer executed on a fallback harness/LLM has status `completed (fallback)` and counts as executed (not `not run`) for clean-round convergence.
  - **Mandatory Provenance Disclosure**: Every compiled report MUST contain a **Reviewer Provenance** table (`Role | Configured Harness / LLM | Actual Harness / LLM | Status`) and, whenever any fallback or panel shrinkage occurred, a **Degraded Diversity Notice** naming the unavailable harness(es), reason, and remaining vendor set. The `<= 2000`-char human summary message MUST also disclose degraded diversity and actual harnesses used.
- **Zero-Runnable-Harness Hard Halt**:
  - **Unconditional Halt**: When zero configured or default `harness_config`s pass preflight (or zero remain after crash retries), **HALT unconditionally**.
  - **No In-Lead Critique**: NEVER run same-context Goldfish critique inside the lead container.
  - **Remediation Signal**: Signal `sciontool status ask_user` + `scion message` (`<= 2000` chars) with concrete remediation instructions (`scion harness-config list`, auth/token refresh, GCP Model Garden IAM/endpoint verification, `<store>/egm-models.yaml` update, and explicit next-step options).
  - **egm-review-loop integration**: Clean-round convergence respects `completed (fallback)`.

---

## 4. The EGM Shared Store

The shared store operates uniformly across all three Scion workspace modes:
**Shared workspace**, **Git repo**, and **Empty per-agent**.

- **Strict resolution precedence (with writability check)**:
  1. If `$EGM_STORE` is set, run `mkdir -p "$EGM_STORE" && test -w "$EGM_STORE"`
     and use `$EGM_STORE` if writable.
  2. Else if `/scion-volumes/scratchpad/` exists and is writable (`test -w`),
     create and use `/scion-volumes/scratchpad/egm/`.
  3. Else inspect mounted volumes via `ls -d /scion-volumes/*/` filtered to
     writable directories (`test -w`). If **exactly one** writable mount exists,
     use `/scion-volumes/<name>/egm/`. If zero writable mounts exist or
     multiple mounts create ambiguity, proceed to step 4.
  4. **Missing-store human gate**: **HALT immediately before launching any
     worker container.** Signal `sciontool status ask_user` + `scion message`
     asking the operator to attach or select a writable shared directory or set
     `$EGM_STORE`.
- **Store layout**:
  - `<store>/egm-models.yaml` lives at the store root.
  - All per-program files live strictly under run-scoped `<store>/<program>/`
    (`briefs/`, `inbox/`, stage reports, and trail files). Nothing
    per-program is written at `<store>/` root.
- **Boundary invariants**:
  - **Single writer per file**: Only the lead writes `briefs/<agent>.md` and
    consolidated reports; each worker writes only its own `inbox/<agent>.md`.
  - **No cross-container PID locks**: Never use PID lockfiles across
    containers.
  - **Repository isolation**: Keep `<store>` strictly outside `openspec/`,
    outside git working trees, and out of git commits.
  - **No ephemeral temp paths**: Never place shared briefs, inbox reports, or
    store state in container-local ephemeral temp directories.

---

## 5. Human Surface

- **Channel and length cap**: Deliver human prompts and replies using
  `sciontool status ask_user` followed by `scion message` into the originating
  conversation, hard-capped at `<= 2000` characters. Write long-form drafts,
  proposals, and consolidated reports into `<store>/<program>/` or the
  workspace artifact path and reference that path in the message.
- **Gate discipline and turn end**: Preserve canonical EGM single-select gate
  rules (ask one question at a time, wait for the answer, provide clear
  action-oriented options with no `(Recommended)` prefix). Always signal the
  appropriate `sciontool status` before every turn ends.
