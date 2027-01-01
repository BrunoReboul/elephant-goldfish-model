<!--
Copyright 2026 Google LLC.
SPDX-License-Identifier: Apache-2.0
-->

# Scion runtime integration

Elephant-Goldfish Model (EGM) integrates with Scion to execute deterministic, multi-agent AI workflows across isolated runtime environments. This guide covers installation, template compilation, worker routing, workspace isolation, model configuration, execution rules, release pinning, and verification.

For general harness support and multi-harness design, see [harnesses.md#support-status--contributing-other-harnesses](harnesses.md#support-status--contributing-other-harnesses) and [../TESTING.md#harness-test-record](../TESTING.md#harness-test-record).

## Support Status & Harness Integration

- **Phase 1 Experimental**: EGM Scion runtime integration is currently Phase 1 Experimental. Scion commands, schema validation, and template imports are fully functional and verified via automated tests.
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

Hub operators can import EGM templates directly via the Scion CLI:

```sh
scion templates import-url --scope global --dry-run --name egm-brainstorm https://raw.githubusercontent.com/BrunoReboul/elephant-goldfish-model/main/adapters/scion/egm-brainstorm.yaml
```

In the Scion Web UI, navigate to **Templates** and click **Load Templates** to inspect, sync, and activate EGM lead workflows.

### Project-Scope Sync Warning

Running `scion templates sync` or `scion start --upload-template` at project scope modifies local project configuration under `.scion/templates/`. Always backup existing templates before syncing, and inspect changes with `scion templates list` and `scion templates show <name>`.

## Workspace Isolation & Storage

Scion supports three distinct workspace isolation modes for EGM execution:

| Workspace Mode | Description |
|---|---|
| **Shared workspace** | Agents share a single mutable worktree. Suitable for fast, collaborative edits with strict concurrency controls. |
| **Git repo** | Each agent runs in a dedicated git clone or branch worktree, ensuring complete branch isolation. |
| **Empty per-agent** | Each agent receives a clean, isolated scratch workspace with no pre-existing repository state. |

- Default Scratchpad: `/scion-volumes/scratchpad/egm/` provides shared persistent scratch storage.
- Store Path: `$EGM_STORE` configures the primary durable state repository. If unset, Scion halts with a missing-store human gate.
- Structured Folders: Workflows automatically organize artifacts into `briefs/`, `inbox/`, and subdirectories outside `openspec/` and standard git tracking.
- Line Counts: Keep individual generated artifacts `<= 500` lines and comprehensive specification reports `<= 2000` lines.

## Model Configuration & Roles-Not-Models

EGM enforces a **Roles-Not-Models** architecture. Harnesses and models are configured independently via optional [egm-models.yaml](../adapters/scion/egm-models.example.yaml) (and validated against [egm-models.schema.json](../adapters/scion/egm-models.schema.json)):

- **GCP Model Garden**: Target specific publisher endpoints (`publishers/google/models/...`).
- **Runtime Flags**: Pass `--harness-config` and `--model` to `scion start` to bind specific model tiers.
- **Preflight Checks**: Scion validates model availability at startup; if a requested model is listed but not runnable, startup halts with a clear error ("listed is not runnable").
- **Reviewer Provenance & Degraded Diversity**: If multiple parallel Goldfish workers fall back to the same default model due to API limits, EGM detects degraded diversity and flags reviewer provenance warnings.
- **Unconditional Zero-Runnable-Harness Halt**: If zero runnable harnesses are detected, Scion halts unconditionally rather than falling back to same-context Goldfish critique.

## Workflows & Execution Rules

### Brainstorming (`egm-brainstorm`)
Dispatches seven parallel Goldfish workers across Scion harnesses to critique proposals from multiple architectural and stylistic lenses.

### Iterative Drafting (`egm-draft` Step 6.3)
Implements iterative document drafting under strict **Drafting-Only Execution Rules**. Step 6.3 automatically invokes in-container `egm-review` to validate draft integrity before final merge.

### Secondary Operations (`egm-review`)
Provides secondary routing and execution for:
- `egm-bootstrap`
- `egm-drift-report`
- `egm-lite`
- `egm-resolve`
- `egm-review-loop`

## Release-Tag Pinning & Rollback

Templates are pinned to immutable GitHub release tags (`vX.Y.Z`).

1. **Backup**: Always backup `.scion/templates/` prior to importing a new release tag.
2. **Import**: Run `scion templates import-url` for the target release tag `vX.Y.Z`.
3. **Rollback**: If regression occurs, restore the backed-up `.scion/templates/` directory or re-import the prior pinned release tag.

## Verification Playbook

### Offline Verification
Run the offline template check and unit test suite:
```sh
python3 scripts/sync_scion_templates.py --check
pytest tests/unit/test_scion.py -k test_scion_doc_completeness
```

### Four-Rung Live Verification
1. **Smoke Test**: Verify Scion CLI startup and template schema validity.
2. **Preflight Test**: Run `scion server preflight` to check workspace modes, `$EGM_STORE`, and harness readiness.
3. **End-to-End Test**: Execute an isolated `egm-brainstorm` run across two test harnesses.
4. **Dogfood Test**: Run a full EGM review cycle on the local repository.

## Maintainer SHA-Pin Re-Sync Recipe

When updating pinned upstream commits in `scripts/sync_scion_templates.py`:

1. Update `PINNED_COMMIT_SHA` (and `GITHUB_REPO` when switching between personal forks and `google/elephant-goldfish-model`) in `scripts/sync_scion_templates.py`.
2. Run `python3 scripts/sync_scion_templates.py` to regenerate mirrored resources and lead manifests.
3. Run flagless `python3 scripts/sync_scion_templates.py --check` to verify synchronization.
   > [!NOTE]
   > CLI flags such as `--sha` and `--repo` are ad-hoc overrides for testing and do not persist for CI `--check`.
