<!--
Copyright 2026 Google LLC.
SPDX-License-Identifier: Apache-2.0
-->

# Scion runtime integration

Elephant-Goldfish Model (EGM) integrates with Scion to execute deterministic, multi-agent AI workflows across isolated runtime environments. This guide covers installation, template compilation, worker routing, workspace isolation, model configuration, execution rules, release pinning, and verification.

For general harness support and multi-harness design, see [harnesses.md#support-status--contributing-other-harnesses](harnesses.md#support-status--contributing-other-harnesses) and [../TESTING.md#harness-test-record](../TESTING.md#harness-test-record).

## Support Status & Harness Integration

- **Phase 1 Experimental**: EGM Scion runtime integration is currently Phase 1 Experimental. Offline template compilation, schema validation, and boundary checks are verified via automated tests; live Hub import and container runs remain pending.
- **Phase 2 Supported**: Graduation to Phase 2 Supported requires live `egm-brainstorm`, `egm-draft`, and `egm-review` execution transcripts across at least two independent harnesses.

## Lead Templates & Goldfish Workers

The EGM Scion adapter compiles three lead templates and eight specialized Goldfish worker agents via `scripts/sync_scion_templates.py`.

### Lead Templates

| Template Name | Description | Included Bundles |
|---|---|---|
| `egm-brainstorm` | Interactive multi-lens ideation and brainstorming lead template dispatching seven isolated Goldfish workers across Scion harnesses. | [`adapters/scion/skills/egm-scion-runtime`](../adapters/scion/skills/egm-scion-runtime), [`skills/egm-brainstorm`](../skills/egm-brainstorm) |
| `egm-draft` | EGM drafting lead template with iterative drafting workflow and Step 6.3 in-container `egm-review` auto-launch. | [`adapters/scion/skills/egm-scion-runtime`](../adapters/scion/skills/egm-scion-runtime), [`skills/egm-draft`](../skills/egm-draft), [`skills/egm-review`](../skills/egm-review), [`skills/egm-review-loop`](../skills/egm-review-loop), [`skills/egm-resolve`](../skills/egm-resolve) |
| `egm-review` | Standalone EGM Goldfish review and secondary EGM operations lead template. | [`adapters/scion/skills/egm-scion-runtime`](../adapters/scion/skills/egm-scion-runtime), [`skills/egm-review`](../skills/egm-review), [`skills/egm-review-loop`](../skills/egm-review-loop), [`skills/egm-resolve`](../skills/egm-resolve), [`skills/egm`](../skills/egm), [`skills/egm-bootstrap`](../skills/egm-bootstrap), [`skills/egm-drift-report`](../skills/egm-drift-report), [`skills/egm-lite`](../skills/egm-lite) |

### Goldfish Workers

- `egm-codebase-details` (`agents/codebase_details.md`)
- `egm-comprehension` (`agents/comprehension.md`)
- `egm-design` (`agents/design_critic.md`)
- `egm-implementation-readiness` (`agents/implementation_readiness.md`)
- `egm-inventive-catalyst` (`agents/inventive_catalyst.md`)
- `egm-structural` (`agents/structural.md`)
- `egm-style` (`agents/style.md`)
- `egm-zoom-out` (`agents/zoom_out.md`)

## Hub Import and Web UI Templates

Hub operators can import EGM templates directly from an immutable release tag (`vX.Y.Z`) via the Scion CLI (using `google/elephant-goldfish-model` for upstream releases, or the fork slug matching `GITHUB_REPO` in `scripts/sync_scion_templates.py` during fork development):

```sh
scion templates import-url https://github.com/google/elephant-goldfish-model/tree/vX.Y.Z/adapters/scion/templates --scope project --dry-run
```

Pass `--scope project|user|global` to target the desired scope, and `--name <template>` when importing a single template folder such as `adapters/scion/templates/egm-brainstorm`. Exact Scion CLI flags and Web UI labels are targeted for Rung 1 live verification.

In the Scion Web UI, navigate to the project detail page and select **Load Templates** to inspect, sync, and activate EGM lead workflows.

### Project-Scope Sync Warning

Running `scion templates sync` or `scion start --upload-template` publishes templates at project scope for every project member. Back up `.scion/templates/` before syncing or re-importing, and verify what was registered with `scion templates list` and `scion templates show <name>`.

## Workspace Isolation & Storage

Scion supports three workspace isolation modes with uniform shared-store behavior:

| Workspace Mode | Description |
|---|---|
| **Shared workspace** | Agents share a single mutable worktree. Suitable for fast, collaborative edits with strict concurrency controls. |
| **Git repo** | Each agent runs in a dedicated git clone or branch worktree, ensuring complete branch isolation. |
| **Empty per-agent** | Each agent receives a clean, isolated scratch workspace with no pre-existing repository state. |

- **Store Resolution Precedence**:
  1. `$EGM_STORE`, if set and writable (`mkdir -p "$EGM_STORE" && test -w "$EGM_STORE"`).
  2. `/scion-volumes/scratchpad/egm/`, if `/scion-volumes/scratchpad/` exists and is writable.
  3. A single writable `/scion-volumes/<name>/egm/` mount when exactly one writable mount exists under `/scion-volumes/`.
  4. **Missing-store human gate**: If zero writable mounts exist or multiple mounts create ambiguity, halt immediately before launching any worker container and ask the operator to configure `$EGM_STORE` or attach a writable volume.
- **Directory Layout & Boundaries**: Keep `<store>/egm-models.yaml` at the store root and scope run artifacts under `<store>/<program>/` (`briefs/<agent>.md`, `inbox/<agent>.md`, `preflight.md`, stage reports, and trail files). Enforce a single writer per file, keep `<store>` strictly outside `openspec/` and git commits, and never store shared state in container-local ephemeral temp directories.
- **Message & Pointer Limits**: Keep `scion start` worker task arguments pointer-only and capped at `<= 500` characters (pointing to `<store>/<program>/briefs/<agent>.md` and `<store>/<program>/inbox/<agent>.md`). Keep human-gate messages (`sciontool status ask_user` + `scion message`) capped at `<= 2000` characters, referencing long-form reports by path.

## Model Configuration & Roles-Not-Models

EGM enforces a **Roles-Not-Models** architecture. Harnesses and models are configured independently via optional [egm-models.yaml](../adapters/scion/egm-models.example.yaml) (validated against [egm-models.schema.json](../adapters/scion/egm-models.schema.json)) and dispatched with:

```sh
scion start <agent> --type <egm-worker> --harness-config <harness_config> --model <model>
```

- **Supported Harnesses & GCP Model Garden**: Targets include `claude`, `gemini`, `codex`, `antigravity`, or registered custom harness-configs, plus GCP Model Garden identifiers such as `publishers/google/models/gemini-2.5-pro`, `publishers/anthropic/models/claude-sonnet-4@20250514`, and `publishers/meta/models/llama-3.3-70b-instruct-maas`.
- **Credential Hygiene**: Never place API keys, bearer tokens, passwords, private GCP project IDs, or credentials in `egm-models.yaml`; Scion harness-configs manage authentication via Hub secrets.
- **Preflight Checks ("listed is not runnable")**: Registered names in `scion harness-config list` do not prove runnability. Before panel dispatch, the lead probes each unique `harness_config` (and `(harness_config, model)` pair) and logs outcomes in `<store>/<program>/preflight.md`. Malformed `egm-models.yaml` files halt immediately with a validation error.
- **Fallback, Reviewer Provenance & Degraded Diversity**: Unavailable targets fall back via the role `fallback` list, remaining runnable `panels` entries, or the runnable project default. Every compiled report includes a **Reviewer Provenance** table and, when fallback or shrinkage occurs, a **Degraded Diversity** notice naming the unavailable targets and remaining vendor set.
- **Unconditional Zero-Runnable-Harness Halt**: If zero runnable harnesses pass preflight (or remain after crash retries), halt unconditionally rather than running same-context Goldfish critique inside the lead container.

## Workflows & Execution Rules

### Brainstorming (`egm-brainstorm`)
Dispatches seven isolated Goldfish workers across Scion harnesses to critique proposals from multiple architectural and stylistic lenses.

### Iterative Drafting (`egm-draft` Step 6.3)
Implements iterative document drafting under **Drafting-Only Execution Rules**. At Step 6.3, the lead explicitly announces exiting `Drafting-Only Execution Rules` before reading `<skills_root>/egm-review/SKILL.md` in-container, enters review mode, and pauses at `egm-review` Step 2's preset gate.

### Secondary Operations (`egm-review`)
Provides standalone Goldfish reviews plus secondary routing and execution for:
- `egm`
- `egm-bootstrap`
- `egm-drift-report`
- `egm-lite`
- `egm-resolve`
- `egm-review-loop`

## Release-Tag Pinning & Rollback

Templates are pinned to immutable GitHub release tags (`vX.Y.Z`).

1. **Backup**: Always back up `.scion/templates/` prior to importing a new release tag.
2. **Import**: Run `scion templates import-url` for the target release tag `vX.Y.Z`.
3. **Rollback**: If regression occurs, restore the backed-up `.scion/templates/` directory or re-import the prior pinned release tag.

## Verification Playbook

### Offline Verification
Run the offline template check and unit test suite:
```sh
python3 scripts/sync_scion_templates.py --check
pytest tests/unit/test_scion.py
```

### Four-Rung Live Verification
1. **Rung 1 — Provision Smoke**: Verify Scion Hub/broker startup, template import (`scion templates import-url` and Web UI **Load Templates**), and workspace resolution.
2. **Rung 2 — Harness Preflight**: Probe configured `harness_config` and `egm-models.yaml` targets, verify `<store>/<program>/preflight.md`, and confirm fallback and zero-harness halt behavior.
3. **Rung 3 — End-to-End Workflows**: Execute `egm-brainstorm`, `egm-draft`, and `egm-review` across at least two independent harnesses and inspect transcripts.
4. **Rung 4 — Dogfood**: Run a full EGM review cycle on a real repository and log any Scion Hub or broker gaps separately rather than modifying Scion source code.

## Maintainer SHA-Pin Re-Sync Recipe

When updating pinned upstream commits in `scripts/sync_scion_templates.py`:

1. Merge any canonical `agents/`, `resources/`, or `skills/` edits to `main` first (never pin a pre-merge feature-branch SHA).
2. Update `PINNED_COMMIT_SHA` (and `GITHUB_REPO` when switching between personal forks and `google/elephant-goldfish-model`) in `scripts/sync_scion_templates.py`.
3. Run `python3 scripts/sync_scion_templates.py` to regenerate mirrored resources and all 11 templates.
4. Run flagless `python3 scripts/sync_scion_templates.py --check` to verify synchronization.
   > [!NOTE]
   > CLI flags such as `--sha` and `--repo` are ad-hoc overrides for testing and do not persist for CI `--check`.
5. Run the offline verification suites (`pytest tests/unit/test_scion.py tests/unit/test_packaging.py tests/unit/test_link_integrity.py tests/unit/test_install_docs.py tests/unit/test_markdown_tables.py`).
