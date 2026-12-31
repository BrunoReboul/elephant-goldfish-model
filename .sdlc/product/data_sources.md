# Data Sources: [Product Initiative / Feature Name]

## Terms Used in This File

* **Product pack**: A structured collection of product artifacts (fact bases, data sources, decision logs, and related documentation) defining a product initiative, feature, or strategy.
* **Data-source register**: An authoritative inventory of all datasets, APIs, user research reports, metrics dashboards, and external references supporting a product pack.
* **Non-escalation rule**: A governing constraint specifying conditions under which issues, data discrepancies, or uncertainties must be resolved locally without escalating upward to leadership or broader review.
* **INFERRED tag**: A required metadata tag (`[INFERRED]`) applied to data sources or data points where provenance, collection methodology, or completeness is indirect or extrapolated.
* **Exit codes**: Standardized return codes or validation check outcomes associated with automated validation of data sources or registry completeness (e.g., `0` for success/valid, non-zero for validation failure or missing references).

---

## 1. Overview & Scope
* **Initiative:** [Name of Product Initiative]
* **Register Owner:** [Data Owner / Product Analyst]
* **Last Updated:** [YYYY-MM-DD]
* **Status:** Draft / Active / Deprecated

## 2. Data-Source Register

| Source ID | Name / Description | Type (API/DB/Survey/Telemetry) | Owner / Contact | Access Path / URI | Refresh Cadence | Reliability Status |
|---|---|---|---|---|---|---|
| DS1 | [e.g., Production Telemetry] | Telemetry | [Team / Service] | `https://metrics.example.com/...` | Real-time | High |
| DS2 | [e.g., User Interview Notes] | Survey / Research | [Researcher] | `/docs/research/...` | Static | `[INFERRED]` Med |

## 3. Non-Escalation Rules & Boundaries
* **Rule NE-1:** Minor schema variations or transient API latency under 5% do not require escalation to engineering leadership; handle locally via retry/fallback and document in audit notes.
* **Rule NE-2:** Missing secondary qualitative surveys do not block progression if primary quantitative data sources (DS1) meet confidence thresholds.

## 4. Exit Codes & Automated Validation
* **Exit Code `0`:** All registered data sources are accessible, schemas validate successfully against contracts, and required metadata is present.
* **Exit Code `1`:** Critical data source unavailable or access denied.
* **Exit Code `2`:** Schema validation mismatch or missing mandatory provenance tags (`[INFERRED]` where applicable).

## 5. Verification Command
* **Verification:** `timeout 60s adlc validate-data-sources --register <path>`
