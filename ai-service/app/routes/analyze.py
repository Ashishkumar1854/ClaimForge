import requests
import concurrent.futures
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.services.pdf_extractor import extract_text_from_bytes
from app.services.claim_extractor import extract_claims
from app.services.research_planner import plan_research_for_claim
from app.services.evidence_researcher import execute_research_for_claim
from app.services.evidence_ranking import rank_evidence_for_claim
from app.services.adversarial_analysis import analyze_adversarial_evidence
from app.services.numerical_temporal_verifier import verify_numerical_and_temporal
from app.services.contradiction_resolver import resolve_contradictions
from app.services.final_judge import judge_claim
from app.services.verifier import verify_claim

import base64
import binascii
import time

router = APIRouter()

class AnalyzeRequest(BaseModel):
    fileData: str
    reportId: Optional[str] = None
    callback_url: Optional[str] = None

def notify_progress(url: str, step: str, progress: dict = None, report_id: str = "unknown"):
    if not url:
        return
    try:
        payload = {"step": step}
        if progress:
            payload["progress"] = progress
        requests.post(url, json=payload, timeout=5)
    except requests.Timeout:
        print(f"[AI][TIMEOUT] report={report_id} layer=BACKEND_CALLBACK step={step} message=\"Backend callback POST timed out after 5s\"")
    except Exception as e:
        print(f"[AI][CALLBACK_ERROR] report={report_id} step={step} message=\"{e}\"")

def error_response(code: str, message: str, status_code: int = 400, step: str = "parsing"):
    return JSONResponse(
        status_code=status_code,
        content={
            "claims": [],
            "error": {
                "code": code,
                "message": message
            },
            "step": step
        }
    )

@router.post("/analyze")
def analyze(request: AnalyzeRequest):
    request_start = time.time()
    report_id = request.reportId or "unknown_report"
    cb = request.callback_url

    print(f"[AI][request_start] report={report_id} time={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(request_start))}")

    try:
        if not request.fileData:
            print(f"[AI][request_error] report={report_id} error=INVALID_REQUEST message=\"Missing PDF payload\"")
            return error_response("INVALID_REQUEST", "Missing PDF payload", 400, "parsing")

        notify_progress(cb, "parsing", report_id=report_id)

        # STAGE 1: PDF EXTRACTION
        stage1_start = time.time()
        print(f"[AI][stage_start] report={report_id} stage=pdf_extraction")
        try:
            pdf_bytes = base64.b64decode(request.fileData, validate=True)
        except (binascii.Error, ValueError) as err:
            print(f"[AI][stage_error] report={report_id} stage=pdf_extraction error=INVALID_PDF message=\"Base64 decode failed\"")
            return error_response("INVALID_PDF", "Uploaded file is not valid base64 PDF data", 422, "parsing")

        try:
            text = extract_text_from_bytes(pdf_bytes)
        except ValueError as err:
            print(f"[AI][stage_error] report={report_id} stage=pdf_extraction error=INVALID_PDF message=\"{err}\"")
            return error_response("INVALID_PDF", "The uploaded file could not be read as a PDF", 422, "parsing")

        stage1_duration = (time.time() - stage1_start) * 1000
        chars_count = len(text)
        print(f"[AI][stage_end] report={report_id} stage=pdf_extraction duration_ms={stage1_duration:.2f} chars={chars_count}")

        if not text.strip():
            print(f"[AI][stage_error] report={report_id} stage=pdf_extraction error=PDF_TEXT_EXTRACT_FAILED message=\"Empty extracted text\"")
            return error_response("PDF_TEXT_EXTRACT_FAILED", "No extractable text was found in the PDF", 422, "parsing")

        # STAGE 2: CLAIM EXTRACTION
        notify_progress(cb, "extracting", report_id=report_id)
        stage2_start = time.time()
        print(f"[AI][stage_start] report={report_id} stage=claim_extraction")
        try:
            claims_list = extract_claims(text)
        except RuntimeError as extraction_error:
            stage2_duration = (time.time() - stage2_start) * 1000
            print(f"[AI][stage_error] report={report_id} stage=claim_extraction duration_ms={stage2_duration:.2f} error={extraction_error}")
            return error_response(
                str(extraction_error),
                "Claim extraction failed",
                502,
                "extracting"
            )
        except Exception as extraction_error:
            stage2_duration = (time.time() - stage2_start) * 1000
            print(f"[AI][stage_error] report={report_id} stage=claim_extraction duration_ms={stage2_duration:.2f} error={extraction_error}")
            return error_response(
                "CLAIM_EXTRACTION_FAILED",
                str(extraction_error),
                502,
                "extracting"
            )

        stage2_duration = (time.time() - stage2_start) * 1000
        claims_count = len(claims_list)
        print(f"[AI][stage_end] report={report_id} stage=claim_extraction duration_ms={stage2_duration:.2f} claims={claims_count}")

        if not claims_list:
            print(f"[AI][stage_warning] report={report_id} stage=claim_extraction message=\"Claims list is empty!\"")

        # ---------------------------------------------------------------
        # CLAIM CAP — limit pipeline throughput to avoid timeouts.
        #
        # Policy (in priority order):
        #   1. Sort claims by importance: HIGH > MEDIUM > LOW
        #   2. Keep at most MAX_HIGH_MEDIUM HIGH/MEDIUM claims
        #   3. Hard cap at MAX_TOTAL claims total
        #
        # This ensures the most important claims are always processed and
        # LOW-importance or ambiguous filler claims do not stall the pipeline.
        # ---------------------------------------------------------------
        MAX_HIGH_MEDIUM = 15
        MAX_TOTAL = 20
        IMPORTANCE_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

        # Stable sort by importance so HIGH claims come first
        claims_list_sorted = sorted(
            claims_list,
            key=lambda c: IMPORTANCE_ORDER.get((c.get("importance") or "MEDIUM").upper(), 1)
        )

        capped_claims: list = []
        high_medium_count = 0
        for c in claims_list_sorted:
            imp = (c.get("importance") or "MEDIUM").upper()
            if imp in {"HIGH", "MEDIUM"}:
                if high_medium_count >= MAX_HIGH_MEDIUM:
                    continue
                high_medium_count += 1
            if len(capped_claims) >= MAX_TOTAL:
                break
            capped_claims.append(c)

        skipped = claims_count - len(capped_claims)
        if skipped > 0:
            print(f"[AI][claim_cap] report={report_id} original={claims_count} capped={len(capped_claims)} skipped={skipped} policy=\"MAX_HIGH_MEDIUM={MAX_HIGH_MEDIUM} MAX_TOTAL={MAX_TOTAL}\"")

        claims_list = capped_claims

        verified_claims = []
        total = len(claims_list)

        notify_progress(cb, "searching", {"done": 0, "total": total}, report_id=report_id)

        # STAGE 3-9: PIPELINE LOOP FOR EACH CLAIM
        loop_start = time.time()
        print(f"[AI][stage_start] report={report_id} stage=pipeline_loop total_claims={total}")

        stage_timing_totals = {
            "research_planning": 0.0,
            "evidence_research": 0.0,
            "evidence_ranking": 0.0,
            "adversarial_analysis": 0.0,
            "numerical_temporal_verification": 0.0,
            "contradiction_resolution": 0.0,
            "final_judge": 0.0
        }

        claim_durations = []

        # ---------------------------------------------------------------
        # GLOBAL PIPELINE BUDGET
        # The backend times out after 300 s. We reserve 240 s for the claim
        # pipeline so there is headroom for extraction + response marshalling.
        # Each claim gets at most PER_CLAIM_BUDGET_SECONDS to complete all
        # pipeline stages (research → ranking → adversarial → verify → judge).
        # Claims that exceed the budget are marked INSUFFICIENT_EVIDENCE and
        # appended to results so the report is still usable.
        # ---------------------------------------------------------------
        PIPELINE_BUDGET_SECONDS = 240
        PER_CLAIM_BUDGET_SECONDS = max(45, int(PIPELINE_BUDGET_SECONDS / max(total, 1)))
        pipeline_deadline = time.time() + PIPELINE_BUDGET_SECONDS

        print(f"[AI][budget] report={report_id} pipeline_budget={PIPELINE_BUDGET_SECONDS}s per_claim_budget={PER_CLAIM_BUDGET_SECONDS}s total_claims={total}")

        # Run up to 5 claims in parallel. Each claim's research already uses
        # MAX_CONCURRENT_RESEARCH=5 internal threads, giving 5×5=25 max concurrent
        # Tavily calls — well within API limits and safe for bounded throughput.
        CLAIM_CONCURRENCY = min(total, 5)
        _pipeline_executor = concurrent.futures.ThreadPoolExecutor(max_workers=CLAIM_CONCURRENCY)
        print(f"[AI][executor] report={report_id} claim_concurrency={CLAIM_CONCURRENCY}")


        def _run_claim_pipeline(_item):
            """Run all pipeline stages for one claim and return the result dict."""
            _rp = plan_research_for_claim(_item)
            _eb = execute_research_for_claim({**_item, "research_plan": _rp})
            _er = rank_evidence_for_claim(_item, _eb.get("evidence") or [])
            _ea = analyze_adversarial_evidence(_item, _er, _eb.get("evidence") or [])
            _ntv = verify_numerical_and_temporal(_item, _eb.get("evidence") or [], _er, _ea)
            _cr = resolve_contradictions(_item, _eb.get("evidence") or [], _er, _ea, _ntv)
            _fj = judge_claim(_item, _eb.get("evidence") or [], _er, _ea, _ntv, _cr)
            return _rp, _eb, _er, _ea, _ntv, _cr, _fj

        # -----------------------------------------------------------------
        # FAN-OUT: submit ALL claims simultaneously, collect results in order
        # -----------------------------------------------------------------
        indexed_items = [
            (i, item)
            for i, item in enumerate(claims_list)
            if (item.get("claim") or item.get("text", "")).strip()
        ]

        # Pre-fill result slots so we can preserve ordering
        result_slots: Dict[int, Any] = {}

        futures = {}
        for i, item in indexed_items:
            fut = _pipeline_executor.submit(_run_claim_pipeline, item)
            futures[fut] = (i, item)

        for fut, (i, item) in futures.items():
            claim_id = item.get("claim_id") or f"claim_{i+1:03d}"
            claim_text = item.get("claim") or item.get("text") or ""
            importance = item.get("importance") or "MEDIUM"
            claim_start_time = time.time()

            # Per-claim deadline: either its own budget or whatever remains globally
            remaining = pipeline_deadline - time.time()
            claim_budget = min(PER_CLAIM_BUDGET_SECONDS, max(remaining - 5, 5))

            print(f"[AI][claim_start] report={report_id} claim={claim_id} index={i+1}/{total} importance={importance} budget_s={claim_budget:.1f}")

            try:
                research_plan, evidence_bundle, evidence_ranking, evidence_analysis, \
                    numerical_temporal_verification, contradiction_resolution, final_judgment = \
                    fut.result(timeout=claim_budget)

                status = final_judgment.get("status") or final_judgment.get("verdict", "INSUFFICIENT_EVIDENCE")
                claim_total_dur = (time.time() - claim_start_time) * 1000
                claim_durations.append((claim_id, claim_total_dur, status))
                print(f"[AI][claim_end] report={report_id} claim={claim_id} duration_ms={claim_total_dur:.2f} verdict={status}")

                claim_obj = {
                    **item,
                    "claim": claim_text,
                    "text": item.get("text") or claim_text,
                    "research_plan": research_plan,
                    "evidence": evidence_bundle.get("evidence") or [],
                    "evidence_research": {
                        "task_results": evidence_bundle.get("task_results") or [],
                        "stats": evidence_bundle.get("stats") or {},
                    },
                    "evidence_ranking": evidence_ranking,
                    "evidence_analysis": evidence_analysis,
                    "numerical_temporal_verification": numerical_temporal_verification,
                    "contradiction_resolution": contradiction_resolution,
                    "final_judgment": final_judgment,
                    "status": status,
                    "confidence": final_judgment.get("confidence", 50),
                    "actualFact": final_judgment.get("actualFact", ""),
                    "explanation": final_judgment.get("explanation") or final_judgment.get("summary", ""),
                    "sources": final_judgment.get("sources", [])
                }
                if final_judgment.get("error"):
                    claim_obj["error"] = final_judgment.get("error")

                # ----------------------------------------------------------------
                # Task 4: Merge ranking annotations back onto top-level evidence
                # items so that claim["evidence"] items carry primary_source,
                # source_type_bucket, and source_tier for the frontend count.
                # evidence_ranking.py already annotates records in-place; this
                # is an explicit safety merge using the ranked_entries index.
                # ----------------------------------------------------------------
                ranked_entries = (evidence_ranking or {}).get("evidence_rankings") or []
                if ranked_entries and claim_obj["evidence"]:
                    rank_by_id: Dict[str, Any] = {
                        ranked_ev.get("evidence_id"): ranked_ev
                        for ranked_ev in ranked_entries
                        if ranked_ev.get("evidence_id")
                    }
                    for ev_item in claim_obj["evidence"]:
                        ev_id = ev_item.get("evidence_id")
                        if ev_id and ev_id in rank_by_id:
                            ranked = rank_by_id[ev_id]
                            ev_item.setdefault("primary_source", ranked.get("primary_source"))
                            ev_item.setdefault("source_type_bucket", ranked.get("source_type_bucket"))
                            ev_item.setdefault("source_tier", ranked.get("source_tier"))

                result_slots[i] = claim_obj

            except concurrent.futures.TimeoutError:
                claim_total_dur = (time.time() - claim_start_time) * 1000
                print(f"[AI][claim_timeout] report={report_id} claim={claim_id} duration_ms={claim_total_dur:.2f} budget_s={claim_budget:.1f}")
                result_slots[i] = {
                    **item,
                    "claim": claim_text,
                    "text": item.get("text") or claim_text,
                    "status": "INSUFFICIENT_EVIDENCE",
                    "confidence": 10,
                    "actualFact": "",
                    "explanation": f"Analysis timed out after {claim_budget:.0f}s. Evidence search may be unavailable or slow.",
                    "sources": [],
                    "evidence": [],
                    "error": {"code": "CLAIM_PIPELINE_TIMEOUT", "message": f"Claim analysis timed out after {claim_budget:.0f}s"}
                }

            except Exception as claim_exc:
                claim_total_dur = (time.time() - claim_start_time) * 1000
                print(f"[AI][claim_error] report={report_id} claim={claim_id} duration_ms={claim_total_dur:.2f} error={claim_exc}")
                result_slots[i] = {
                    **item,
                    "claim": claim_text,
                    "text": item.get("text") or claim_text,
                    "status": "INSUFFICIENT_EVIDENCE",
                    "confidence": 0,
                    "actualFact": "",
                    "explanation": f"Pipeline error: {str(claim_exc)[:200]}",
                    "sources": [],
                    "evidence": [],
                    "error": {"code": "CLAIM_PIPELINE_ERROR", "message": str(claim_exc)[:300]}
                }

            notify_progress(cb, "searching", {"done": len(result_slots), "total": total}, report_id=report_id)

        # Assemble verified_claims in original document order
        verified_claims = [result_slots[i] for i in sorted(result_slots.keys())]


        loop_duration = (time.time() - loop_start) * 1000
        print(f"[AI][stage_end] report={report_id} stage=pipeline_loop duration_ms={loop_duration:.2f} claims_processed={len(verified_claims)}")

        # Print cumulative breakdown across stages
        print(f"=== STAGE CUMULATIVE TIMING BREAKDOWN (report={report_id}) ===")
        print(f"  pdf_extraction:                   {stage1_duration:.2f} ms")
        print(f"  claim_extraction:                 {stage2_duration:.2f} ms")
        print(f"  research_planning (total):        {stage_timing_totals['research_planning']:.2f} ms")
        print(f"  evidence_research (total):        {stage_timing_totals['evidence_research']:.2f} ms")
        print(f"  evidence_ranking (total):         {stage_timing_totals['evidence_ranking']:.2f} ms")
        print(f"  adversarial_analysis (total):     {stage_timing_totals['adversarial_analysis']:.2f} ms")
        print(f"  numerical_temporal (total):       {stage_timing_totals['numerical_temporal_verification']:.2f} ms")
        print(f"  contradiction_resolution (total): {stage_timing_totals['contradiction_resolution']:.2f} ms")
        print(f"  final_judge (total):              {stage_timing_totals['final_judge']:.2f} ms")

        # Print top 5 slowest claims
        sorted_claims = sorted(claim_durations, key=lambda x: x[1], reverse=True)
        print(f"=== SLOWEST CLAIMS (top 5) ===")
        for rank_idx, (c_id, c_dur, c_v) in enumerate(sorted_claims[:5], start=1):
            print(f"  #{rank_idx} claim={c_id} duration_ms={c_dur:.2f} verdict={c_v}")

        notify_progress(cb, "verifying", report_id=report_id)

        total_request_dur = (time.time() - request_start) * 1000
        print(f"[AI][request_end] report={report_id} total_duration_ms={total_request_dur:.2f}")

        return JSONResponse(
            status_code=200,
            content={
                "claims": verified_claims
            }
        )
    except Exception as e:
        total_request_dur = (time.time() - request_start) * 1000
        print(f"[AI][request_error] report={report_id} total_duration_ms={total_request_dur:.2f} error=\"{e}\"")
        return error_response("ANALYSIS_FAILED", "Unexpected analysis failure", 500, "parsing")
