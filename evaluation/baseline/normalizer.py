from __future__ import annotations

from typing import Any, Dict, Iterable, List


TARGET_VERDICTS = {
    "VERIFIED",
    "CONTRADICTED",
    "PARTIALLY_SUPPORTED",
    "OUTDATED",
    "UNVERIFIABLE",
    "AMBIGUOUS",
}

LEGACY_TO_TARGET = {
    "VERIFIED": "VERIFIED",
    "INACCURATE": "PARTIALLY_SUPPORTED",
    "FALSE": "CONTRADICTED",
}

UNVERIFIABLE_ERROR_CODES = {
    "SEARCH_FAILED",
    "NO_EVIDENCE_FOUND",
    "VERIFICATION_FAILED",
    "VERIFICATION_EMPTY_RESPONSE",
    "VERIFICATION_MALFORMED_JSON",
    "VERIFICATION_INVALID_SCHEMA",
    "AI_ANALYSIS_FAILED",
    "AI_SERVICE_ERROR",
}


def normalize_prediction(raw_claim: Dict[str, Any]) -> Dict[str, Any]:
    status = str(raw_claim.get("status") or "").upper()
    explanation = str(raw_claim.get("explanation") or "").lower()
    actual_fact = str(raw_claim.get("actualFact") or "").lower()
    sources = raw_claim.get("sources") or []
    error = raw_claim.get("error") or {}
    error_code = str(error.get("code") or "").upper()

    if status == "VERIFIED":
        verdict = "VERIFIED"
    elif status == "INACCURATE":
        if any(token in explanation or token in actual_fact for token in ["outdated", "no longer", "once true", "historical", "former"]):
            verdict = "OUTDATED"
        else:
            verdict = "PARTIALLY_SUPPORTED"
    elif status == "FALSE":
        if not sources or error_code in UNVERIFIABLE_ERROR_CODES or any(token in explanation for token in ["no supporting evidence", "search failed", "verification failed"]):
            verdict = "UNVERIFIABLE"
        else:
            verdict = "CONTRADICTED"
    else:
        if "ambiguous" in explanation:
            verdict = "AMBIGUOUS"
        elif not sources:
            verdict = "UNVERIFIABLE"
        else:
            verdict = "CONTRADICTED"

    return {
        "verdict": verdict,
        "raw_status": status,
        "confidence": raw_claim.get("confidence"),
        "actualFact": raw_claim.get("actualFact", ""),
        "explanation": raw_claim.get("explanation", ""),
        "sources": sources,
        "error": raw_claim.get("error"),
    }


def predicted_evidence_is_authoritative(predicted_sources: List[Dict[str, Any]], evidence_basis: List[Dict[str, Any]]) -> bool:
    if not evidence_basis:
        return False

    expected_domains = set()
    for basis in evidence_basis:
        url = str(basis.get("url") or "")
        if "://" in url:
            domain = url.split("://", 1)[1].split("/", 1)[0].lower()
            expected_domains.add(domain)

    if not expected_domains:
        return False

    for source in predicted_sources:
        url = str(source.get("url") or "")
        if "://" not in url:
            continue
        domain = url.split("://", 1)[1].split("/", 1)[0].lower()
        if domain in expected_domains:
            return True

    return False
