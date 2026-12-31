# Decision Log: [Product Initiative / Feature Name]

## Terms Used in This File

* **Product pack**: A structured collection of product artifacts (fact bases, data sources, decision logs, and related documentation) defining a product initiative, feature, or strategy.
* **Decision log**: An immutable, chronological record of product, architectural, and strategic decisions made throughout the lifecycle of a product initiative, including context, rationale, and consequences.
* **Append-only check**: A validation rule or mechanism ensuring that decision log entries and historical records can only be appended and never retroactively mutated, edited in place, or deleted.
* **Non-escalation rule**: A governing constraint specifying conditions under which decisions or trade-offs can be resolved locally without escalation to higher-level review boards.
* **Exit codes**: Standardized return codes or validation check outcomes associated with automated validation of append-only integrity checks or decision log schema completeness (e.g., `0` for valid append-only history, non-zero for historical mutation or schema errors).

---

## 1. Overview & Scope
* **Initiative:** [Name of Product Initiative]
* **Log Maintainer:** [Product Lead / TPM]
* **Last Updated:** [YYYY-MM-DD]
* **Status:** Active

## 2. Append-Only & Integrity Rules
* **Append-Only Policy:** Existing decision log entries are strictly immutable. Corrections or revocations must be recorded as new, subsequent decision entries referencing prior decisions rather than editing historical lines.
* **Append-Only Verification Check:** Automated verification ensures git commit history and file diffs for this decision log contain only additions (or authorized append blocks) without modifications to past stamped rows.

## 3. Non-Escalation Rules
* **Rule NE-1:** Tactical implementation decisions within existing architectural bounds do not require escalation to the steering committee.
* **Rule NE-2:** Decisions reversing previously approved strategic bets require explicit escalation and cross-functional sign-off.

## 4. Decision Log Entries

| Decision ID | Date | Title / Subject | Status (Proposed/Approved/Superseded) | Context & Rationale | Consequences & Trade-offs | Sign-off / Owner |
|---|---|---|---|---|---|---|
| D1 | [YYYY-MM-DD] | [Decision Title] | Approved | [Why this decision was made] | [Expected impacts and trade-offs] | [Owner Name] |
| D2 | 2026-12-31 | PRD Approval: EGM Scion Team Templates | Approved | Approved by Bruno Reboul (Engineering Lead) on 2026-12-31. Original targets: MET-01: Verification pass rate (`--check`, smoke, preflight, e2e `brainstorm`/`draft`/`review`, dogfood on >=2 harnesses): target 100% by 2027-02-28; MET-02: Skill-prose drift and existing-harness regressions: target 0 by 2027-02-28; MET-03: Worker spawn or lost-report retry rate: target <=5% retries by 2027-02-28; MET-04: Adopting Scion projects completing >=1 `/egm-review` without manual edits: target >=3 projects by 2027-04-30. Kill criteria: **KILL-01** (`2027-01-21`, pre-Stage-2): Smoke fails, 2-container `../../resources/` spike fails, or grilling gets `<2/3` commits → Maintainer and EGM maintainers stop before Stage 2.; **KILL-02** (`2027-02-28`): `MET-03 > 5%` retries in dogfood → engineering lead blocks supported status.; **KILL-03** (`2027-02-28`): `MET-02 != 0` → engineering lead moves port to a separate repo.; **KILL-04** (`2027-04-30`): `MET-04 < 2` adopting projects 60 days post-release → EGM maintainers archive or externalize `adapters/scion/`.. | Approved PRD stored at .sdlc/product/prds/egm-scion-team-templates.md. Targets set for outcome review. | Bruno Reboul (Engineering Lead) |

## 5. Exit Codes & Verification
* **Exit Code `0`:** Decision log adheres to append-only check rules and all schema entries are valid.
* **Exit Code `1`:** Append-only violation detected (historical rows modified).
* **Exit Code `2`:** Decision entry missing mandatory metadata fields.
* **Verification Command:** `timeout 60s adlc validate-decision-log --log <path>`
