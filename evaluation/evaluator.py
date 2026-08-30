from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from baseline.ai_service_client import ServiceResult, analyze_pdf_bytes
from baseline.normalizer import (
    TARGET_VERDICTS,
    LEGACY_TO_TARGET,
    normalize_prediction,
    predicted_evidence_is_authoritative,
)
from baseline.pdf_builder import build_pdf_bytes


CASES_PATH = ROOT / "cases" / "manifest.json"
GROUND_TRUTH_PATH = ROOT / "ground_truth" / "manifest.json"
RESULTS_PATH = ROOT / "results" / "baseline.json"

POSITIVE_VERDICTS = {"VERIFIED", "PARTIALLY_SUPPORTED"}
NEGATIVE_VERDICTS = {"CONTRADICTED", "OUTDATED", "UNVERIFIABLE", "AMBIGUOUS"}


@dataclass
class CaseRun:
    case_id: str
    title: str
    expected_verdict: str
    predicted_verdict: str
    raw_status: str
    confidence: Any
    processing_time_seconds: float
    evidence_correct: bool
    raw_http_status: int
    source_count: int
    error_code: str | None = None
    error_message: str | None = None


class EvaluationBlocked(RuntimeError):
    pass


def load_manifest(path: Path) -> List[Dict[str, Any]]:
    return json.loads(path.read_text())


def index_by_id(items: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {item["id"]: item for item in items}


def detect_blocking_error(result: ServiceResult) -> Tuple[bool, str | None]:
    error_obj = result.payload.get("error") or {}
    code = str(error_obj.get("code") or "").upper()
    message = str(error_obj.get("message") or "").lower()
    combined = f"{code} {message}"

    if "credit_balance_exhausted" in combined or "no credits remaining" in combined:
        return True, "OpenAI quota exhausted in the AI service."
    if code in {"CLAIM_EXTRACTION_FAILED", "ANALYSIS_FAILED", "AI_ANALYSIS_FAILED"} and (
        "credit_balance_exhausted" in combined or "no credits remaining" in combined
    ):
        return True, "OpenAI quota exhausted in the AI service."

    return False, None


def run_case(case: Dict[str, Any], ai_service_url: str) -> CaseRun:
    pdf_bytes = build_pdf_bytes(case["title"], case["document_text"])
    service_result = analyze_pdf_bytes(pdf_bytes, ai_service_url=ai_service_url)

    if service_result.http_status >= 400:
        blocked, reason = detect_blocking_error(service_result)
        if blocked:
            raise EvaluationBlocked(reason or "Execution blocked by AI service quota.")

        error_obj = service_result.payload.get("error") or {}
        raise RuntimeError(
            f"AI service returned HTTP {service_result.http_status}: "
            f"{error_obj.get('code') or 'UNKNOWN_ERROR'} - {error_obj.get('message') or service_result.payload}"
        )

    claims = service_result.payload.get("claims") or []
    if not isinstance(claims, list):
        raise RuntimeError("AI service returned a malformed claims payload.")

    if not claims:
        normalized = {
            "verdict": "UNVERIFIABLE",
            "raw_status": "FALSE",
            "confidence": None,
            "actualFact": "",
            "explanation": "No claims were extracted.",
            "sources": [],
            "error": {"code": "NO_CLAIMS_EXTRACTED", "message": "No claims were returned by the AI service"},
        }
    else:
        normalized = normalize_prediction(claims[0])

    evidence_ok = predicted_evidence_is_authoritative(
        normalized.get("sources") or [],
        case.get("evidence_basis") or [],
    )

    return CaseRun(
        case_id=case["id"],
        title=case["title"],
        expected_verdict=case["expected_verdict"],
        predicted_verdict=normalized["verdict"],
        raw_status=normalized["raw_status"],
        confidence=normalized.get("confidence"),
        processing_time_seconds=service_result.elapsed_seconds,
        evidence_correct=evidence_ok,
        raw_http_status=service_result.http_status,
        source_count=len(normalized.get("sources") or []),
        error_code=(normalized.get("error") or {}).get("code") if normalized.get("error") else None,
        error_message=(normalized.get("error") or {}).get("message") if normalized.get("error") else None,
    )


def summarize(runs: List[CaseRun]) -> Dict[str, Any]:
    total = len(runs)
    exact = sum(1 for run in runs if run.predicted_verdict == run.expected_verdict)
    false_positives = sum(
        1
        for run in runs
        if run.expected_verdict in NEGATIVE_VERDICTS and run.predicted_verdict in POSITIVE_VERDICTS
    )
    false_negatives = sum(
        1
        for run in runs
        if run.expected_verdict in POSITIVE_VERDICTS and run.predicted_verdict in NEGATIVE_VERDICTS
    )
    unverifiable_total = sum(1 for run in runs if run.expected_verdict == "UNVERIFIABLE")
    unverifiable_detected = sum(
        1 for run in runs if run.expected_verdict == "UNVERIFIABLE" and run.predicted_verdict == "UNVERIFIABLE"
    )
    evidence_correct = sum(1 for run in runs if run.evidence_correct)
    avg_time = sum(run.processing_time_seconds for run in runs) / total if total else 0.0

    return {
        "total_cases": total,
        "verdict_accuracy": exact / total if total else 0.0,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "unverifiable_detection_rate": unverifiable_detected / unverifiable_total if unverifiable_total else 0.0,
        "evidence_correctness_rate": evidence_correct / total if total else 0.0,
        "average_processing_time_seconds": avg_time,
    }


def write_results(report: Dict[str, Any]) -> None:
    RESULTS_PATH.write_text(json.dumps(report, indent=2, sort_keys=False))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the ClaimForge Phase 3 baseline evaluation.")
    parser.add_argument(
        "--ai-service-url",
        default="http://localhost:8000",
        help="Base URL of the running AI service.",
    )
    parser.add_argument(
        "--results-path",
        default=str(RESULTS_PATH),
        help="Where to write the baseline results JSON if the evaluation completes.",
    )
    args = parser.parse_args()

    cases = load_manifest(CASES_PATH)
    ground_truth = index_by_id(load_manifest(GROUND_TRUTH_PATH))

    runs: List[CaseRun] = []
    started = time.time()
    blocked_reason: str | None = None

    for case in cases:
        gt = ground_truth.get(case["id"])
        if not gt:
            raise RuntimeError(f"Missing ground truth for case: {case['id']}")

        if gt["expected_verdict"] not in TARGET_VERDICTS:
            raise RuntimeError(f"Invalid expected verdict for {case['id']}: {gt['expected_verdict']}")

        try:
            run = run_case(case, args.ai_service_url)
            runs.append(run)
            print(
                f"{run.case_id}: expected={run.expected_verdict} "
                f"predicted={run.predicted_verdict} "
                f"time={run.processing_time_seconds:.2f}s "
                f"sources={run.source_count}"
            )
        except EvaluationBlocked as blocked:
            blocked_reason = str(blocked)
            print(f"BLOCKED: {blocked_reason}")
            break

    if blocked_reason:
        print("Evaluation stopped before completion. No baseline metrics were written.")
        return 2

    report = {
        "status": "complete",
        "baseline": "current_simple_satyscan_pipeline",
        "generated_at_epoch": started,
        "ai_service_url": args.ai_service_url,
        "metrics": summarize(runs),
        "cases": [asdict(run) for run in runs],
        "notes": [
            "Predictions are normalized from the current three legacy verdicts to the Phase 3 target taxonomy.",
            "The evaluation bypasses MongoDB and calls the AI service directly.",
        ],
    }

    output_path = Path(args.results_path)
    output_path.write_text(json.dumps(report, indent=2))
    print(f"Wrote results to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
