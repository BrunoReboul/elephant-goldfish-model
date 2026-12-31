# Fact Base: [Product Initiative / Feature Name]

## Terms Used in This File

<!--
Ubiquitous Language Syntax:
Define canonical terms in bold bullet points with optional banned synonyms:
* **<Canonical Term>**: <Definition>. _Avoid_: <synonym1>, <synonym2>.
Linters enforce canonical terms across PRDs and User Stories, rejecting banned synonyms.
-->
* **Product pack**: A structured collection of product artifacts (fact bases, data sources, decision logs, and related documentation) defining a product initiative, feature, or strategy. _Avoid_: product bundle, spec suite.
* **Fact base**: A verified, structured repository of factual claims, data points, and observations regarding user needs, market conditions, or system capabilities underpinning a product pack. _Avoid_: truth repo, fact sheet.
* **Product gap**: An identified deficiency, unserved user need, or capability mismatch between current product state and required market/user requirements. _Avoid_: missing feature, feature hole.
* **Strategic bet**: A deliberate directional hypothesis or initiative undertaken under uncertainty with defined hypotheses, success metrics, and validation checkpoints. _Avoid_: gamble, speculative guess.
* **INFERRED tag**: A required metadata tag (`[INFERRED]`) applied to statements, estimates, or conclusions derived indirectly where direct empirical data is missing or incomplete.

---

## 1. Overview & Scope
* **Initiative:** [Name of Product Initiative]
* **Owner:** [Product Owner / Lead]
* **Last Updated:** [YYYY-MM-DD]
* **Status:** Draft / Under Review / Approved

## 2. Fact Base Register

| ID | Category | Fact / Observation | Source / Evidence | Confidence (High/Med/Low) | Notes / Tags |
|---|---|---|---|---|---|
| F1 | [e.g., User Behavior] | [Factual statement or observation] | [Reference to data source or study] | High | [e.g., Verified via telemetry] |
| F2 | [e.g., Market Condition] | [Factual statement or observation] | [Reference] | Med | `[INFERRED]` [Explanation if inferred] |

## 3. Product Gaps

| Gap ID | Description | Impacted User Segment | Severity (Critical/Major/Minor) | Proposed Mitigation / Alignment |
|---|---|---|---|---|
| G1 | [Description of product gap] | [User persona / segment] | Major | [How this gap is addressed] |

## 4. Strategic Bets

| Bet ID | Hypothesis | Key Assumptions | Success Metrics | Validation Checkpoint |
|---|---|---|---|---|
| SB1 | [If we do X, then Y will happen...] | [Assumption 1, 2] | [Target metric] | [Date / Milestone] |

## 5. Verification & Audit Trail
* **Verification Command:** `timeout 60s adlc validate-pack --fact-base <path>`
* **Append-Only / Integrity Requirements:** Fact base entries must maintain provenance traceability. Any unverified claims must carry the `[INFERRED]` tag.
