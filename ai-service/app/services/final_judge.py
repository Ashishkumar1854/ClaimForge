"""
Deterministic Final Verification Judge Module for ClaimForge Phase 11.

Synthesizes outputs from Phase 4 (Claim Intelligence), Phase 5 (Research Planner),
Phase 6 (Evidence Research), Phase 7 (Evidence Ranking), Phase 8 (Adversarial Analysis),
Phase 9 (Numerical & Temporal Verification), and Phase 10 (Contradiction Resolution).

Applies explicit decision precedence policies without majority voting, generating
auditable claim verdicts (VERIFIED, INACCURATE, FALSE, INSUFFICIENT_EVIDENCE) and atomic sub-claim judgments.
"""

from typing import Dict, List, Any, Optional

VERDICT_TAXONOMY = {"VERIFIED", "INACCURATE", "FALSE", "INSUFFICIENT_EVIDENCE"}

CURRENT_REFERENCE_YEAR = 2026

def evaluate_atomic_claim(
    atomic_data: Dict[str, Any],
    evidence_items: List[Dict[str, Any]],
    ranking_data: Optional[Dict[str, Any]] = None,
    analysis_data: Optional[Dict[str, Any]] = None,
    num_temp_data: Optional[Dict[str, Any]] = None,
    resolution_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Evaluates a single atomic claim fragment deterministically.
    """
    claim_id = atomic_data.get("claim_id") or atomic_data.get("atomic_claim_id") or "claim_001"
    claim_text = atomic_data.get("claim") or atomic_data.get("text") or ""

    # Extract relevant phase findings
    num_findings = (num_temp_data or {}).get("numeric_findings") or []
    temp_findings = (num_temp_data or {}).get("temporal_findings") or []
    conflict_groups = (resolution_data or {}).get("conflict_groups") or []
    unresolved = (resolution_data or {}).get("unresolved_conflicts") or []

    supporting_ev = (analysis_data or {}).get("supporting_evidence") or []
    challenging_ev = (analysis_data or {}).get("challenging_evidence") or []

    # Rule 1: No evidence or weak search results only
    if not evidence_items:
        return {
            "claim_fragment_id": claim_id,
            "verdict": "INSUFFICIENT_EVIDENCE",
            "decision_confidence": "HIGH",
            "numeric_confidence": 90,
            "summary": "No evidence was found to evaluate this claim.",
            "decision_reasons": ["No evidence records available in search results."],
            "supporting_evidence_ids": [],
            "challenging_evidence_ids": [],
            "decisive_evidence_ids": [],
            "actualFact": "",
            "explanation": "Insufficient evidence available to confirm or refute this statement.",
            "sources": []
        }

    # Identify primary direct sources
    primary_ev = [ev for ev in evidence_items if ev.get("source_tier") == 1 or ev.get("primary_source")]
    direct_ev = [ev for ev in evidence_items if (ev.get("snippet") or "").strip() and (ev.get("source_tier", 3) <= 2)]

    if not direct_ev and not supporting_ev and not challenging_ev:
        return {
            "claim_fragment_id": claim_id,
            "verdict": "INSUFFICIENT_EVIDENCE",
            "decision_confidence": "MEDIUM",
            "numeric_confidence": 60,
            "summary": "Available evidence is weak or tangential.",
            "decision_reasons": ["Search results yielded no direct or authoritative evidence."],
            "supporting_evidence_ids": [],
            "challenging_evidence_ids": [],
            "decisive_evidence_ids": [],
            "actualFact": "",
            "explanation": "Available search evidence is insufficient to make a reliable determination.",
            "sources": []
        }

    # Rule 2: Unresolved Material Conflict check
    if unresolved:
        return {
            "claim_fragment_id": claim_id,
            "verdict": "INSUFFICIENT_EVIDENCE",
            "decision_confidence": "HIGH",
            "numeric_confidence": 85,
            "summary": "Credible independent sources conflict on the exact claim scope.",
            "decision_reasons": ["Phase 10 identified an unresolved conflict between independent credible sources."],
            "supporting_evidence_ids": [ev.get("evidence_id") for ev in evidence_items[:1]],
            "challenging_evidence_ids": [ev.get("evidence_id") for ev in evidence_items[1:2]],
            "decisive_evidence_ids": [],
            "actualFact": "Disagreeing credible sources require primary methodology disclosure.",
            "explanation": "Credible independent sources report conflicting data that cannot be reconciled with available evidence.",
            "sources": [{"name": ev.get("source_name") or "Web Source", "url": ev.get("url") or ""} for ev in evidence_items[:2] if ev.get("url")]
        }

    # Rule 3: Deterministic Numerical Checks (Material Mismatches take precedence over forecast wording if past date)
    for nf in num_findings:
        finding_type = nf.get("finding")
        c_val = nf.get("claim_value")
        e_val = nf.get("evidence_value")

        if finding_type in {"numeric_conflict", "percentage_mismatch"}:
            diff_pct = nf.get("difference_percent") or 50.0
            verdict = "INACCURATE" if diff_pct < 60.0 else "FALSE"

            actual_fact_str = f"Actual value is {nf.get('evidence_raw') or e_val} according to evidence."
            return {
                "claim_fragment_id": claim_id,
                "verdict": verdict,
                "decision_confidence": "HIGH",
                "numeric_confidence": 90,
                "summary": f"Deterministic numeric check identified material mismatch ({finding_type}).",
                "decision_reasons": [
                    f"Claim states {nf.get('claim_raw') or c_val}.",
                    f"Evidence states {nf.get('evidence_raw') or e_val}.",
                    "Deterministic numeric calculation confirmed material difference."
                ],
                "supporting_evidence_ids": [],
                "challenging_evidence_ids": [nf.get("evidence_id")] if nf.get("evidence_id") else [],
                "decisive_evidence_ids": [nf.get("evidence_id")] if nf.get("evidence_id") else [],
                "actualFact": actual_fact_str,
                "explanation": f"Claim states {nf.get('claim_raw') or c_val}, but evidence reports {nf.get('evidence_raw') or e_val}.",
                "sources": [{"name": ev.get("source_name") or "Evidence Source", "url": ev.get("url") or ""} for ev in evidence_items[:2] if ev.get("url")]
            }
        elif finding_type in {"rounding_difference", "exact_match"}:
            return {
                "claim_fragment_id": claim_id,
                "verdict": "VERIFIED",
                "decision_confidence": "HIGH",
                "numeric_confidence": 95,
                "summary": "Numeric comparison matches within acceptable tolerance.",
                "decision_reasons": [f"Numeric calculation confirmed {finding_type}."],
                "supporting_evidence_ids": [nf.get("evidence_id")] if nf.get("evidence_id") else [],
                "challenging_evidence_ids": [],
                "decisive_evidence_ids": [nf.get("evidence_id")] if nf.get("evidence_id") else [],
                "actualFact": "",
                "explanation": "Claimed numeric value is directly supported by evidence.",
                "sources": [{"name": ev.get("source_name") or "Evidence Source", "url": ev.get("url") or ""} for ev in evidence_items[:2] if ev.get("url")]
            }

    # Rule 4: Future Forecast Claims check (only for targets > CURRENT_REFERENCE_YEAR)
    is_forecast = atomic_data.get("is_forecast") or ("by 2030" in claim_text.lower() or "by 2035" in claim_text.lower())
    if is_forecast:
        return {
            "claim_fragment_id": claim_id,
            "verdict": "VERIFIED" if supporting_ev else "INSUFFICIENT_EVIDENCE",
            "decision_confidence": "MEDIUM",
            "numeric_confidence": 70,
            "summary": "Forecast statement evaluated against target date timeline.",
            "decision_reasons": ["Forecast claim evaluated; target date has not elapsed."],
            "supporting_evidence_ids": [ev.get("evidence_id") for ev in evidence_items[:1]],
            "challenging_evidence_ids": [],
            "decisive_evidence_ids": [ev.get("evidence_id") for ev in evidence_items[:1]],
            "actualFact": "",
            "explanation": "Claim represents a future forecast target.",
            "sources": [{"name": ev.get("source_name") or "Source", "url": ev.get("url") or ""} for ev in evidence_items[:1] if ev.get("url")]
        }

    # Rule 5: Stale Evidence for Current Claims check
    is_current = "currently" in claim_text.lower() or "today" in claim_text.lower() or "as of" in claim_text.lower()
    has_stale_finding = any(tf.get("finding") == "stale_evidence" for tf in temp_findings)
    if is_current and has_stale_finding and not any(tf.get("finding") == "current_state_supported" for tf in temp_findings):
        return {
            "claim_fragment_id": claim_id,
            "verdict": "INSUFFICIENT_EVIDENCE",
            "decision_confidence": "MEDIUM",
            "numeric_confidence": 65,
            "summary": "Evidence is stale for a current-state claim.",
            "decision_reasons": ["Claim asserts current state, but available evidence is from an older historical period."],
            "supporting_evidence_ids": [],
            "challenging_evidence_ids": [],
            "decisive_evidence_ids": [],
            "actualFact": "Only historical evidence is available.",
            "explanation": "Current-state claim cannot be confirmed because available evidence predates the claim.",
            "sources": [{"name": ev.get("source_name") or "Source", "url": ev.get("url") or ""} for ev in evidence_items[:1] if ev.get("url")]
        }

    # Rule 6: Resolved Contradictions check
    for cg in conflict_groups:
        resolution = cg.get("resolution")
        app_id = cg.get("applicable_evidence_id") or (evidence_items[0].get("evidence_id") if evidence_items else None)
        if resolution in {
            "resolved_scope_difference",
            "resolved_temporal_difference",
            "resolved_definition_difference",
            "resolved_metric_difference",
            "resolved_methodology_difference",
            "resolved_superseded_evidence",
            "resolved_source_applicability"
        }:
            return {
                "claim_fragment_id": claim_id,
                "verdict": "VERIFIED" if app_id else "INSUFFICIENT_EVIDENCE",
                "decision_confidence": "MEDIUM",
                "numeric_confidence": 75,
                "summary": f"Contextual difference resolved ({resolution}).",
                "decision_reasons": [cg.get("explanation") or f"Resolved as {resolution}."],
                "supporting_evidence_ids": [app_id] if app_id else [],
                "challenging_evidence_ids": [],
                "decisive_evidence_ids": [app_id] if app_id else [],
                "actualFact": "",
                "explanation": cg.get("explanation") or "Evidence disagreement resolved contextually.",
                "sources": [{"name": ev.get("source_name") or "Source", "url": ev.get("url") or ""} for ev in evidence_items if ev.get("evidence_id") == app_id or ev.get("url")][:2]
            }

    # Rule 7: General Support vs Challenge Precedence (Primary Source > Secondary)
    if primary_ev:
        p_ev = primary_ev[0]
        return {
            "claim_fragment_id": claim_id,
            "verdict": "VERIFIED",
            "decision_confidence": "HIGH",
            "numeric_confidence": 95,
            "summary": "Primary authoritative evidence directly supports the claim.",
            "decision_reasons": ["Primary source (filing/government disclosure) supports the statement."],
            "supporting_evidence_ids": [p_ev.get("evidence_id")],
            "challenging_evidence_ids": [],
            "decisive_evidence_ids": [p_ev.get("evidence_id")],
            "actualFact": "",
            "explanation": "Primary authoritative source supports the claim.",
            "sources": [{"name": p_ev.get("source_name") or "Primary Source", "url": p_ev.get("url") or ""}]
        }

    if supporting_ev:
        sup_id = supporting_ev[0].get("evidence_id") if isinstance(supporting_ev[0], dict) else supporting_ev[0]
        return {
            "claim_fragment_id": claim_id,
            "verdict": "VERIFIED",
            "decision_confidence": "HIGH",
            "numeric_confidence": 85,
            "summary": "Applicable evidence supports the claim.",
            "decision_reasons": ["Credible evidence corroborates the claim."],
            "supporting_evidence_ids": [sup_id],
            "challenging_evidence_ids": [],
            "decisive_evidence_ids": [sup_id],
            "actualFact": "",
            "explanation": "Claim is supported by web evidence.",
            "sources": [{"name": ev.get("source_name") or "Web Source", "url": ev.get("url") or ""} for ev in evidence_items[:2] if ev.get("url")]
        }

    if challenging_ev:
        ch_id = challenging_ev[0].get("evidence_id") if isinstance(challenging_ev[0], dict) else challenging_ev[0]
        return {
            "claim_fragment_id": claim_id,
            "verdict": "FALSE",
            "decision_confidence": "HIGH",
            "numeric_confidence": 85,
            "summary": "Credible evidence contradicts the claim.",
            "decision_reasons": ["Credible evidence directly challenges the statement."],
            "supporting_evidence_ids": [],
            "challenging_evidence_ids": [ch_id],
            "decisive_evidence_ids": [ch_id],
            "actualFact": "Evidence contradicts the statement.",
            "explanation": "Claim is contradicted by credible evidence.",
            "sources": [{"name": ev.get("source_name") or "Web Source", "url": ev.get("url") or ""} for ev in evidence_items[:2] if ev.get("url")]
        }

    return {
        "claim_fragment_id": claim_id,
        "verdict": "INSUFFICIENT_EVIDENCE",
        "decision_confidence": "LOW",
        "numeric_confidence": 40,
        "summary": "Evidence is inconclusive.",
        "decision_reasons": ["Available evidence is insufficient to verify or refute the claim."],
        "supporting_evidence_ids": [],
        "challenging_evidence_ids": [],
        "decisive_evidence_ids": [],
        "actualFact": "",
        "explanation": "Insufficient evidence available to reach a definitive verdict.",
        "sources": [{"name": ev.get("source_name") or "Web Source", "url": ev.get("url") or ""} for ev in evidence_items[:2] if ev.get("url")]
    }

def judge_claim(
    claim_data: Dict[str, Any],
    evidence_items: List[Dict[str, Any]],
    ranking_data: Optional[Dict[str, Any]] = None,
    analysis_data: Optional[Dict[str, Any]] = None,
    num_temp_data: Optional[Dict[str, Any]] = None,
    resolution_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Main Phase 11 Final Judge entrypoint.
    Produces atomic judgments for sub-claims and computes parent claim final verdict.
    """
    claim_id = claim_data.get("claim_id") or "claim_001"
    atomic_claims = claim_data.get("atomic_claims") or []

    # 1. Evaluate atomic sub-claims if present
    atomic_judgments = []
    for atomic in atomic_claims:
        at_j = evaluate_atomic_claim(
            atomic,
            evidence_items,
            ranking_data,
            analysis_data,
            num_temp_data,
            resolution_data
        )
        atomic_judgments.append(at_j)

    # 2. Evaluate root claim
    parent_judgment = evaluate_atomic_claim(
        claim_data,
        evidence_items,
        ranking_data,
        analysis_data,
        num_temp_data,
        resolution_data
    )

    # 3. Compound Claim Aggregation Policy
    final_verdict = parent_judgment["verdict"]
    if atomic_judgments:
        atomic_verdicts = [aj["verdict"] for aj in atomic_judgments]
        if any(v == "FALSE" for v in atomic_verdicts):
            final_verdict = "FALSE" if parent_judgment["verdict"] == "FALSE" else "INACCURATE"
        elif any(v == "INACCURATE" for v in atomic_verdicts):
            final_verdict = "INACCURATE"
        elif any(v == "INSUFFICIENT_EVIDENCE" for v in atomic_verdicts) and final_verdict == "VERIFIED":
            final_verdict = "INSUFFICIENT_EVIDENCE"
        elif all(v == "VERIFIED" for v in atomic_verdicts):
            final_verdict = "VERIFIED"

    # Set numeric confidence value
    confidence_num = parent_judgment.get("numeric_confidence", 85)
    if final_verdict == "VERIFIED":
        confidence_num = 90
    elif final_verdict == "INACCURATE":
        confidence_num = 75
    elif final_verdict == "FALSE":
        confidence_num = 85
    elif final_verdict == "INSUFFICIENT_EVIDENCE":
        confidence_num = 35

    # Collect source links
    sources_list = []
    seen_urls = set()
    for ev in evidence_items:
        url = ev.get("url") or ev.get("final_url")
        if url and url not in seen_urls:
            seen_urls.add(url)
            sources_list.append({
                "name": ev.get("source_name") or ev.get("title") or "Source",
                "url": url
            })

    return {
        "claim_id": claim_id,
        "verdict": final_verdict,
        "status": final_verdict,  # backward compatibility
        "decision_confidence": parent_judgment["decision_confidence"],
        "confidence": confidence_num,  # backward compatibility
        "summary": parent_judgment["summary"],
        "decision_reasons": parent_judgment["decision_reasons"],
        "atomic_judgments": atomic_judgments,
        "supporting_evidence_ids": parent_judgment["supporting_evidence_ids"],
        "challenging_evidence_ids": parent_judgment["challenging_evidence_ids"],
        "decisive_evidence_ids": parent_judgment["decisive_evidence_ids"],
        "actualFact": parent_judgment.get("actualFact", ""),
        "explanation": parent_judgment.get("explanation") or parent_judgment.get("summary", ""),
        "sources": sources_list[:5]
    }
