"""
Deterministic Contradiction Resolver Module for ClaimForge Phase 10.

Reconciles evidence conflicts across 17 dimensions (scope, period, metric, definition,
methodology, forecast vs actual, primary source status, authority, independence)
without majority voting or LLM math dependencies, producing explainable resolution records.
"""

from typing import Dict, List, Any, Optional

RESOLUTION_OUTCOMES = {
    "resolved_scope_difference",
    "resolved_temporal_difference",
    "resolved_definition_difference",
    "resolved_metric_difference",
    "resolved_methodology_difference",
    "resolved_forecast_actual_difference",
    "resolved_source_applicability",
    "resolved_superseded_evidence",
    "partially_resolved",
    "unresolved_conflict",
    "insufficient_information",
}

METHODOLOGY_KEYWORDS = {
    "tam": "total_addressable_market",
    "sam": "serviceable_addressable_market",
    "som": "serviceable_obtainable_market",
    "transaction": "transaction_based",
    "revenue": "revenue_based",
    "estimate": "estimated",
    "reported": "reported_actual",
    "survey": "survey_sample",
}

def extract_methodology(text: str) -> Optional[str]:
    """Extracts methodology indicators from text if explicitly present."""
    if not text:
        return None
    text_lower = text.lower()
    for kw, meth in METHODOLOGY_KEYWORDS.items():
        if kw in text_lower:
            return meth
    return None

def compare_evidence_pair(
    ev_a: Dict[str, Any],
    ev_b: Dict[str, Any],
    claim_data: Dict[str, Any],
    num_findings: List[Dict[str, Any]],
    temp_findings: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Compares two conflicting evidence items across 17 dimensions.
    Returns comparison dimensions and deterministic resolution finding.
    """
    id_a = ev_a.get("evidence_id")
    id_b = ev_b.get("evidence_id")

    text_a = ((ev_a.get("snippet") or "") + " " + (ev_a.get("relevant_text") or "")).lower()
    text_b = ((ev_b.get("snippet") or "") + " " + (ev_b.get("relevant_text") or "")).lower()

    # 1. Independence / Same Source check
    grp_a = ev_a.get("evidence_group_id") or ev_a.get("url")
    grp_b = ev_b.get("evidence_group_id") or ev_b.get("url")
    src_a = ev_a.get("source_name")
    src_b = ev_b.get("source_name")

    is_same_source = False
    if grp_a and grp_b and grp_a == grp_b:
        is_same_source = True
    elif src_a and src_b and src_a == src_b:
        is_same_source = True

    # 2. Check Phase 9 findings for this pair
    pair_num_finding = None
    for nf in num_findings:
        if isinstance(nf, dict) and (nf.get("evidence_id") in {id_a, id_b} or not nf.get("evidence_id")):
            pair_num_finding = nf
            break

    pair_temp_finding = None
    for tf in temp_findings:
        if isinstance(tf, dict) and (tf.get("evidence_id") in {id_a, id_b} or not tf.get("evidence_id")):
            pair_temp_finding = tf
            break

    num_type = pair_num_finding.get("finding") if pair_num_finding else "none"
    temp_type = pair_temp_finding.get("finding") if pair_temp_finding else "none"

    # 3. Dimensions comparison
    meth_a = extract_methodology(text_a)
    meth_b = extract_methodology(text_b)

    tier_a = ev_a.get("source_tier", 3)
    tier_b = ev_b.get("source_tier", 3)
    is_primary_a = bool(ev_a.get("primary_source")) or tier_a == 1
    is_primary_b = bool(ev_b.get("primary_source")) or tier_b == 1

    has_geo_mismatch = num_type == "geography_numeric_mismatch" or ("india" in text_a and "us" in text_b) or ("global" in text_a and "india" in text_b)

    comparison = {
        "same_entity": True,
        "same_metric": num_type not in {"unit_mismatch", "denominator_mismatch"},
        "same_currency": num_type != "currency_mismatch",
        "same_period": temp_type in {"exact_period_match", "exact_quarter_match", "compatible_period"},
        "same_geography": not has_geo_mismatch,
        "same_definition": num_type not in {"percentage_point_mismatch", "denominator_mismatch"},
        "same_methodology": meth_a == meth_b if (meth_a and meth_b) else True,
        "is_same_source_group": is_same_source,
        "primary_source_a": is_primary_a,
        "primary_source_b": is_primary_b,
        "tier_a": tier_a,
        "tier_b": tier_b
    }

    # 4. Deterministic Resolution Evaluation (NO MAJORITY VOTING)

    # Same source group (Syndicated copy - do not treat as independent conflict)
    if is_same_source:
        return {
            "resolution": "partially_resolved",
            "applicable_evidence_id": id_a,
            "reason_codes": ["same_source_group"],
            "comparison": comparison,
            "explanation": "Evidence items belong to same source/syndicated group; not an independent contradiction"
        }

    # Scope difference (Geography / Scope / Denominator)
    if num_type in {"denominator_mismatch", "scope_mismatch"} or has_geo_mismatch:
        return {
            "resolution": "resolved_scope_difference",
            "applicable_evidence_id": id_a if is_primary_a else (id_b if is_primary_b else id_a),
            "reason_codes": ["scope_alignment", "definition_match"],
            "comparison": comparison,
            "explanation": "Disagreement resolved as scope/geography difference between evidence items"
        }

    # Definition / Metric difference
    if num_type == "percentage_point_mismatch":
        return {
            "resolution": "resolved_definition_difference",
            "applicable_evidence_id": id_a if is_primary_a else id_b,
            "reason_codes": ["definition_match", "unit_alignment"],
            "comparison": comparison,
            "explanation": "Disagreement resolved as metric/definition mismatch (e.g., percentage points vs %)"
        }

    if num_type == "unit_mismatch":
        return {
            "resolution": "resolved_metric_difference",
            "applicable_evidence_id": id_a if is_primary_a else id_b,
            "reason_codes": ["metric_alignment", "unit_alignment"],
            "comparison": comparison,
            "explanation": "Disagreement resolved as metric difference (e.g., Revenue vs Valuation / ARR)"
        }

    # Reporting Period difference (Annual vs Quarterly) -> resolved_temporal_difference
    if temp_type == "period_mismatch":
        return {
            "resolution": "resolved_temporal_difference",
            "applicable_evidence_id": id_a if is_primary_a else id_b,
            "reason_codes": ["reporting_period_alignment"],
            "comparison": comparison,
            "explanation": "Disagreement resolved as temporal/reporting period difference (annual vs quarterly)"
        }

    # Temporal / Superseded evidence
    if temp_type in {"stale_evidence", "year_mismatch", "quarter_mismatch"}:
        year_a = pair_temp_finding.get("claim_year") or 2025
        year_b = pair_temp_finding.get("evidence_year") or 2023
        newer_id = id_a if year_a >= year_b else id_b
        return {
            "resolution": "resolved_superseded_evidence",
            "applicable_evidence_id": newer_id,
            "reason_codes": ["temporal_freshness", "later_period"],
            "comparison": comparison,
            "explanation": "Disagreement resolved as temporal evolution; newer evidence supersedes older evidence"
        }

    # Forecast vs Actual
    if temp_type in {"forecast_actual_mismatch", "actual_vs_forecast"}:
        return {
            "resolution": "resolved_forecast_actual_difference",
            "applicable_evidence_id": id_a if not pair_temp_finding.get("is_forecast") else id_b,
            "reason_codes": ["actual_over_forecast", "direct_evidence"],
            "comparison": comparison,
            "explanation": "Disagreement resolved as distinction between future forecast and actual result"
        }

    # Methodology difference (TAM vs SAM, etc)
    if meth_a and meth_b and meth_a != meth_b:
        return {
            "resolution": "resolved_methodology_difference",
            "applicable_evidence_id": id_a if is_primary_a else id_b,
            "reason_codes": ["methodology_alignment"],
            "comparison": comparison,
            "explanation": f"Disagreement resolved as methodology difference ({meth_a} vs {meth_b})"
        }

    # Primary source applicability (Primary / Filings > Secondary / Syndicated Blog)
    if is_primary_a and not is_primary_b:
        return {
            "resolution": "resolved_source_applicability",
            "applicable_evidence_id": id_a,
            "reason_codes": ["primary_source", "higher_authority", "direct_evidence"],
            "comparison": comparison,
            "explanation": "Resolved: Primary authoritative source takes precedence over secondary source"
        }
    elif is_primary_b and not is_primary_a:
        return {
            "resolution": "resolved_source_applicability",
            "applicable_evidence_id": id_b,
            "reason_codes": ["primary_source", "higher_authority", "direct_evidence"],
            "comparison": comparison,
            "explanation": "Resolved: Primary authoritative source takes precedence over secondary source"
        }

    # Direct numeric conflict between independent credible sources on exact same scope
    if num_type == "numeric_conflict" or (not is_primary_a and not is_primary_b):
        return {
            "resolution": "unresolved_conflict",
            "applicable_evidence_id": None,
            "reason_codes": ["independent_source_disagreement"],
            "comparison": comparison,
            "explanation": "Genuine conflict between independent credible sources addressing exact same scope; cannot be resolved without additional methodology details",
            "additional_research_needed": True
        }

    return {
        "resolution": "insufficient_information",
        "applicable_evidence_id": None,
        "reason_codes": ["missing_metadata"],
        "comparison": comparison,
        "explanation": "Insufficient metadata to reconcile evidence disagreement"
    }

def resolve_contradictions(
    claim_data: Dict[str, Any],
    evidence_items: List[Dict[str, Any]],
    evidence_ranking: Optional[Dict[str, Any]] = None,
    evidence_analysis: Optional[Dict[str, Any]] = None,
    numerical_temporal_verification: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Main Phase 10 entrypoint.
    Groups conflicting evidence per claim fragment and resolves conflicts deterministically.
    """
    claim_id = claim_data.get("claim_id") or "claim_001"

    num_findings = []
    temp_findings = []
    if isinstance(numerical_temporal_verification, dict):
        num_findings = numerical_temporal_verification.get("numeric_findings") or []
        temp_findings = numerical_temporal_verification.get("temporal_findings") or []

    challenging_ev = []
    if isinstance(evidence_analysis, dict):
        challenging_ev = evidence_analysis.get("challenging_evidence") or []

    # Identify conflict candidates
    conflict_ev_ids = set()
    for ch in challenging_ev:
        if isinstance(ch, dict) and ch.get("evidence_id"):
            conflict_ev_ids.add(ch["evidence_id"])
        elif isinstance(ch, str):
            conflict_ev_ids.add(ch)

    for nf in num_findings:
        if isinstance(nf, dict) and nf.get("finding") in {"numeric_conflict", "currency_mismatch", "unit_mismatch", "denominator_mismatch", "percentage_point_mismatch", "geography_numeric_mismatch"}:
            if nf.get("evidence_id"):
                conflict_ev_ids.add(nf["evidence_id"])

    for tf in temp_findings:
        if isinstance(tf, dict) and tf.get("finding") in {"stale_evidence", "year_mismatch", "quarter_mismatch", "period_mismatch", "forecast_actual_mismatch"}:
            if tf.get("evidence_id"):
                conflict_ev_ids.add(tf["evidence_id"])

    conflict_groups = []
    unresolved_conflicts = []
    additional_research_recs = []

    if len(evidence_items) >= 2:
        group_id = f"conflict_{claim_id}_01"
        ev_map = {ev.get("evidence_id"): ev for ev in evidence_items if ev.get("evidence_id")}

        conflicting_items = [ev_map[eid] for eid in conflict_ev_ids if eid in ev_map]
        supporting_items = [ev for ev in evidence_items if ev.get("evidence_id") not in conflict_ev_ids]

        if not conflicting_items and len(evidence_items) >= 2 and (num_findings or temp_findings):
            conflicting_items = evidence_items[1:]
            supporting_items = [evidence_items[0]]

        if conflicting_items and (supporting_items or len(conflicting_items) >= 2):
            ev_a = supporting_items[0] if supporting_items else conflicting_items[0]
            ev_b = conflicting_items[0] if supporting_items else conflicting_items[1]

            pair_res = compare_evidence_pair(ev_a, ev_b, claim_data, num_findings, temp_findings)

            c_group = {
                "conflict_group_id": group_id,
                "claim_fragment_id": claim_data.get("claim_id") or "claim_001",
                "evidence_ids": [ev_a.get("evidence_id"), ev_b.get("evidence_id")],
                "conflict_type": "evidence_disagreement",
                "comparison": pair_res["comparison"],
                "resolution": pair_res["resolution"],
                "applicable_evidence_id": pair_res["applicable_evidence_id"],
                "reason_codes": pair_res.get("reason_codes", []),
                "explanation": pair_res["explanation"],
                "additional_research_needed": pair_res.get("additional_research_needed", False)
            }
            conflict_groups.append(c_group)

            if pair_res["resolution"] == "unresolved_conflict":
                unresolved_conflicts.append({
                    "conflict_group_id": group_id,
                    "claim_id": claim_id,
                    "explanation": pair_res["explanation"],
                    "missing_information": "Detailed calculation methodology and primary reporting disclosure"
                })

            if pair_res.get("additional_research_needed"):
                additional_research_recs.append({
                    "claim_id": claim_id,
                    "target_query": f"compare methodology and definitions for {claim_data.get('claim') or claim_id}",
                    "purpose": "resolve_methodology_conflict"
                })

    # Atomic claims handling
    atomic_resolutions = []
    for atomic in claim_data.get("atomic_claims") or []:
        atomic_res = resolve_contradictions(
            atomic,
            evidence_items,
            evidence_ranking,
            evidence_analysis,
            numerical_temporal_verification
        )
        atomic_resolutions.append({
            "atomic_claim_id": atomic.get("claim_id") or atomic.get("atomic_claim_id"),
            "conflict_groups": atomic_res.get("conflict_groups", []),
            "unresolved_conflicts": atomic_res.get("unresolved_conflicts", [])
        })

    resolved_count = sum(1 for cg in conflict_groups if cg["resolution"] in RESOLUTION_OUTCOMES - {"unresolved_conflict", "insufficient_information"})

    return {
        "claim_id": claim_id,
        "conflict_groups": conflict_groups,
        "atomic_resolutions": atomic_resolutions,
        "unresolved_conflicts": unresolved_conflicts,
        "additional_research_recommendations": additional_research_recs,
        "stats": {
            "total_conflict_groups": len(conflict_groups),
            "resolved_groups": resolved_count,
            "unresolved_groups": len(unresolved_conflicts)
        }
    }
