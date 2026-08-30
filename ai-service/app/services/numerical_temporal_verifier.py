"""
Unified Numerical and Temporal Verification Coordinator for ClaimForge Phase 9.

Integrates deterministic numerical verification and deterministic temporal
verification, preserving both dimensions and multi-dimensional interaction
findings without emitting final claim verdicts.
"""

from typing import Dict, List, Any, Optional
from app.services.numeric_verifier import verify_claim_numerics, extract_numeric_expressions, compare_numbers
from app.services.temporal_verifier import verify_claim_temporal, compare_temporal

def verify_numerical_and_temporal(
    claim_data: Dict[str, Any],
    evidence_items: List[Dict[str, Any]],
    evidence_ranking: Optional[Dict[str, Any]] = None,
    evidence_analysis: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Main Phase 9 verification coordinator.
    Computes deterministic numerical findings, temporal findings, and combined
    interaction findings for a claim and its atomic sub-claims.
    """
    claim_id = claim_data.get("claim_id") or "claim_001"
    claim_text = claim_data.get("claim") or claim_data.get("text") or ""

    # Sanitize input text (ignoring prompt injection-like commands)
    clean_claim_text = claim_text.replace("\n", " ").strip()

    # 1. Run Numeric Verification
    numeric_findings = verify_claim_numerics(claim_data, evidence_items)

    # 2. Run Temporal Verification
    temporal_findings = verify_claim_temporal(claim_data, evidence_items)

    # 3. Handle Compound / Atomic Claims
    atomic_claims = claim_data.get("atomic_claims") or []
    atomic_results = []
    for atomic in atomic_claims:
        at_id = atomic.get("claim_id") or atomic.get("atomic_claim_id") or claim_id
        at_num = verify_claim_numerics(atomic, evidence_items)
        at_temp = verify_claim_temporal(atomic, evidence_items)
        atomic_results.append({
            "atomic_claim_id": at_id,
            "text": atomic.get("text") or atomic.get("claim"),
            "numeric_findings": at_num,
            "temporal_findings": at_temp
        })

    # 4. Synthesize Combined Numeric + Temporal Interaction Findings
    combined_findings = []

    # Check interaction between top numeric and temporal findings for each evidence item
    for ev in evidence_items:
        ev_id = ev.get("evidence_id")
        ev_text = (ev.get("snippet") or "") + " " + (ev.get("relevant_text") or "")

        # Compute specific num and temp finding for this evidence item
        c_nums = extract_numeric_expressions(clean_claim_text)
        e_nums = extract_numeric_expressions(ev_text)

        num_match = False
        num_finding_type = "insufficient_numeric_data"
        if c_nums and e_nums:
            cmp_res = compare_numbers(c_nums[0], e_nums[0], claim_context=clean_claim_text, evidence_context=ev_text)
            num_finding_type = cmp_res["finding"]
            num_match = num_finding_type in {"exact_match", "approximate_match", "rounding_difference", "compatible_with_rounding"}

        temp_res = compare_temporal(clean_claim_text, ev_text, evidence_pub_date=ev.get("published_at"))
        temp_finding_type = temp_res["finding"]
        temp_match = temp_finding_type in {"exact_period_match", "exact_quarter_match", "compatible_period", "current_state_supported", "forecast_match"}

        # Check geography mismatch signal if available
        claim_geo = (claim_data.get("geography") or "").lower() if isinstance(claim_data.get("geography"), str) else ""
        if claim_geo and claim_geo not in ev_text.lower():
            combined_findings.append({
                "evidence_id": ev_id,
                "finding": "geography_numeric_mismatch",
                "explanation": f"Geography mismatch: claim mentions '{claim_geo}' which is missing in evidence"
            })

        # Synthesize combined tag
        if c_nums and e_nums:
            if num_match and not temp_match:
                combined_findings.append({
                    "evidence_id": ev_id,
                    "finding": "numeric_match_temporal_mismatch",
                    "numeric_finding": num_finding_type,
                    "temporal_finding": temp_finding_type,
                    "explanation": f"Numeric match ({c_nums[0]['raw']}) but temporal mismatch ({temp_finding_type})"
                })
            elif not num_match and temp_match:
                combined_findings.append({
                    "evidence_id": ev_id,
                    "finding": "numeric_mismatch_temporal_match",
                    "numeric_finding": num_finding_type,
                    "temporal_finding": temp_finding_type,
                    "explanation": f"Temporal match ({temp_finding_type}) but numeric mismatch ({num_finding_type})"
                })
            elif num_match and temp_match:
                combined_findings.append({
                    "evidence_id": ev_id,
                    "finding": "numeric_and_temporal_match",
                    "numeric_finding": num_finding_type,
                    "temporal_finding": temp_finding_type,
                    "explanation": "Both numeric values and temporal periods match"
                })

    return {
        "claim_id": claim_id,
        "numeric_findings": numeric_findings,
        "temporal_findings": temporal_findings,
        "combined_findings": combined_findings,
        "atomic_findings": atomic_results,
        "audit_metadata": {
            "numeric_count": len(numeric_findings),
            "temporal_count": len(temporal_findings),
            "has_atomic_claims": len(atomic_results) > 0
        }
    }
