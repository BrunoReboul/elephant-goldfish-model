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

## 5. Exit Codes & Verification
* **Exit Code `0`:** Decision log adheres to append-only check rules and all schema entries are valid.
* **Exit Code `1`:** Append-only violation detected (historical rows modified).
* **Exit Code `2`:** Decision entry missing mandatory metadata fields.
* **Verification Command:** `timeout 60s adlc validate-decision-log --log <path>`
