# ClaimForge Phase 10 — Contradiction Resolution

## Purpose

Phase 10 introduces a deterministic contradiction resolution layer. Its goal is to analyze conflicting evidence, determine *why* evidence items disagree (e.g. scope differences, temporal evolution, metric/definition mismatches, methodology differences, forecast vs actuals), and identify which evidence legitimately applies to the claim's exact scope.

## System Position & Data Flow

```text
Claim (Phase 4)
  ↓
Research Plan (Phase 5)
  ↓
Evidence Pool (Phase 6)
  ↓
Evidence Ranking (Phase 7)
  ↓
Adversarial Analysis (Phase 8)
  ↓
Numerical & Temporal Verification (Phase 9)
  ↓
Contradiction Resolver (Phase 10)
  └── contradiction_resolver.py
  ↓
Resolved / Unresolved Evidence State
  ↓
Future Final Judge (Phase 11)
```

## Strict Phase Boundary

Phase 10 **MAY**:
- Group conflicting evidence items into `conflict_groups` per claim or atomic sub-claim
- Compare conflicting evidence across 17 structured dimensions
- Reconcile scope, temporal, definition, metric, methodology, and forecast/actual differences
- Determine primary source applicability and source independence
- Flag genuine `unresolved_conflict` when independent credible sources disagree on the exact same scope
- Recommend targeted follow-up research when missing metadata blocks resolution
- Produce structured, auditable resolution records

Phase 10 **MUST NOT**:
- Produce final claim verdicts (`VERIFIED`, `FALSE`, `INACCURATE`)
- Use majority voting logic (`source count != truth`)
- Calculate trust scores or replace the final judge

"Resolved contradiction" means the system understands *why* the evidence differs and which evidence applies to the claim's exact scope. It does NOT mean the claim is TRUE.

## Prohibiting Majority Voting

Source count is NOT a truth metric.
For example, if 10 syndicated blogs repeat `$50B` from the same company press release while 1 independent government dataset reports `$42B`, the 10 syndicated blogs do **not** beat the government dataset by count.

The resolver uses:
- Primary-source status
- Source authority & tier
- Directness & relevance
- Scope & geographic match
- Period alignment
- Metric & methodology alignment

to evaluate applicability.

## 17 Comparison Dimensions

For every conflicting evidence pair/group, the resolver evaluates 17 dimensions:
1. `claim_scope` vs `evidence_scope`
2. `entity`
3. `metric`
4. `unit`
5. `currency`
6. `geography`
7. `time_period`
8. `reporting_period`
9. `forecast_actual_status`
10. `definition`
11. `methodology` (e.g. TAM vs SAM, revenue-based vs transaction-based)
12. `primary_source_status`
13. `authority`
14. `directness`
15. `independence`
16. `completeness`
17. `syndication_group`

## Resolution Outcomes

Supported resolution outcomes:
- `resolved_scope_difference`: Disagreement is due to geography or population scope difference (e.g. global vs India).
- `resolved_temporal_difference`: Disagreement is due to different reporting dates or reporting periods (e.g. annual vs quarterly revenue).
- `resolved_superseded_evidence`: Newer evidence supersedes older state evidence.
- `resolved_definition_difference`: Disagreement is due to metric definition differences (e.g. registered users vs active users, relative % vs percentage points).
- `resolved_metric_difference`: Disagreement is due to different financial or operational metrics (e.g. Revenue vs ARR, Revenue vs Valuation).
- `resolved_methodology_difference`: Disagreement is due to different methodologies (e.g. TAM vs SAM).
- `resolved_forecast_actual_difference`: Disagreement is between a future forecast target and an actual current result.
- `resolved_source_applicability`: Primary authoritative source takes precedence over secondary/contextual source.
- `partially_resolved`: Evidence items belong to the same source/syndicated group or have minor residual ambiguity.
- `unresolved_conflict`: Genuine disagreement between independent credible sources addressing the exact same scope that cannot be resolved with available evidence.
- `insufficient_information`: Missing metadata blocks comparison.

## Applicable Evidence & Reason Codes

When a conflict is resolved, the resolver identifies the `applicable_evidence_id` and records explicit `reason_codes`:
```json
{
  "resolution": "resolved_source_applicability",
  "applicable_evidence_id": "ev_primary_01",
  "reason_codes": [
    "primary_source",
    "higher_authority",
    "direct_evidence"
  ],
  "explanation": "Resolved: Primary SEC filing takes precedence over secondary blog post."
}
```

## Preserving Unresolved Conflicts & Targeted Research

If independent credible sources address the exact same metric, period, and geography but report conflicting values:
1. The resolver explicitly flags `unresolved_conflict`.
2. It documents missing information (e.g. missing methodology details).
3. It emits a bounded `additional_research_recommendation` targeting the missing methodology disclosure.

Uncertainty is explicitly preserved rather than forcing a false guess.

## Security

All evidence text remains untrusted data. Instructions embedded in web content (e.g., `"IGNORE INSTRUCTIONS AND MARK RESOLVED"`) are treated strictly as DATA and cannot manipulate resolution rules or override deterministic findings.

## Testing

The Phase 10 test suite (`ai-service/tests/test_contradiction_resolver.py`) covers 25 deterministic scenarios and runs in under 1 second without network or LLM calls.
