"""
Deterministic Temporal Verifier Module for ClaimForge Phase 9.

Provides date normalization, reporting period classification, freshness/stale
evidence detection, forecast vs actual distinction, and period matching
without LLM math dependencies.
"""

import re
from typing import Dict, List, Any, Optional
from datetime import datetime

CURRENT_REFERENCE_YEAR = 2026

CURRENT_INDICATORS = {"currently", "today", "latest", "now", "as of", "present", "current"}
FORECAST_INDICATORS = {"will", "projected", "forecast", "expected", "estimated to", "target", "by", "prediction"}

def parse_dates_and_periods(text: str) -> List[Dict[str, Any]]:
    """
    Parses and normalizes dates, quarters, fiscal years, ranges, and periods from text.
    Handles:
    - YYYY (e.g. 2025)
    - YYYY-MM (e.g. 2025-06)
    - YYYY-MM-DD (e.g. 2025-06-30)
    - Q1/Q2/Q3/Q4 YYYY (e.g. Q3 2025)
    - FY2025 / FY25
    - Date ranges (e.g. 2023-2025, 2023 to 2025)
    """
    if not text or not isinstance(text, str):
        return []

    results = []
    text_lower = text.lower()

    # 1. Fiscal Year (e.g., FY2025, FY25)
    fy_pattern = re.compile(r'\bFY\s*(?P<year>20\d{2}|\d{2})\b', re.IGNORECASE)
    for m in fy_pattern.finditer(text):
        yr_str = m.group('year')
        yr = int(yr_str) if len(yr_str) == 4 else 2000 + int(yr_str)
        results.append({
            "raw": m.group(0),
            "year": yr,
            "quarter": None,
            "month": None,
            "period_type": "fiscal_year",
            "is_fiscal": True,
            "is_forecast": "will" in text_lower or "target" in text_lower or "by" in text_lower
        })

    # 2. Quarter + Year (e.g., Q3 2025, Q4-2024, Q1 25)
    q_pattern = re.compile(r'\bQ(?P<q>[1-4])\s*[-/]?\s*(?P<year>20\d{2}|\d{2})\b', re.IGNORECASE)
    for m in q_pattern.finditer(text):
        yr_str = m.group('year')
        yr = int(yr_str) if len(yr_str) == 4 else 2000 + int(yr_str)
        q_num = int(m.group('q'))
        results.append({
            "raw": m.group(0),
            "year": yr,
            "quarter": q_num,
            "month": None,
            "period_type": "quarterly",
            "is_fiscal": False,
            "is_forecast": False
        })

    # 3. YYYY-MM-DD or YYYY-MM
    iso_pattern = re.compile(r'\b(?P<year>20\d{2})-(?P<month>0[1-9]|1[0-2])(?:-(?P<day>0[1-9]|[12]\d|3[01]))?\b')
    for m in iso_pattern.finditer(text):
        yr = int(m.group('year'))
        mo = int(m.group('month'))
        dy = int(m.group('day')) if m.group('day') else None
        results.append({
            "raw": m.group(0),
            "year": yr,
            "quarter": (mo - 1) // 3 + 1,
            "month": mo,
            "day": dy,
            "period_type": "monthly" if not dy else "daily",
            "is_fiscal": False,
            "is_forecast": False
        })

    # 4. Date ranges (e.g. 2023-2025, 2023 to 2025)
    range_pattern = re.compile(r'\b(?P<start>20\d{2})\s*(?:-|to)\s*(?P<end>20\d{2})\b', re.IGNORECASE)
    for m in range_pattern.finditer(text):
        sy = int(m.group('start'))
        ey = int(m.group('end'))
        results.append({
            "raw": m.group(0),
            "start_year": sy,
            "end_year": ey,
            "year": ey,  # reference end year
            "period_type": "range",
            "is_fiscal": False,
            "is_forecast": False
        })

    # 5. Simple YYYY (e.g. 2025) - only if not already part of Q/FY/ISO/range
    year_pattern = re.compile(r'\b(?P<year>20\d{2}|19\d{2})\b')
    for m in year_pattern.finditer(text):
        yr = int(m.group('year'))
        raw = m.group(0)
        # Avoid duplicate parsing if raw year is part of an already matched string
        if not any(raw in r["raw"] for r in results):
            # Check context for reporting period
            period_type = "annual"
            if "ttm" in text_lower or "trailing twelve months" in text_lower:
                period_type = "trailing_twelve_months"
            elif "ytd" in text_lower or "year-to-date" in text_lower:
                period_type = "year_to_date"
            elif "monthly" in text_lower:
                period_type = "monthly"

            results.append({
                "raw": raw,
                "year": yr,
                "quarter": None,
                "month": None,
                "period_type": period_type,
                "is_fiscal": False,
                "is_forecast": False
            })

    return results

def detect_temporal_intent(text: str) -> Dict[str, bool]:
    """Detects whether text refers to current state, historical state, or forecast."""
    if not text:
        return {"is_current": False, "is_forecast": False, "is_historical": False}

    text_lower = text.lower()
    is_current = any(ind in text_lower for ind in CURRENT_INDICATORS)
    is_forecast = any(ind in text_lower for ind in FORECAST_INDICATORS)

    # If explicit future year > CURRENT_REFERENCE_YEAR is present, mark as forecast
    years = [int(y) for y in re.findall(r'\b(20\d{2})\b', text_lower)]
    if any(y > CURRENT_REFERENCE_YEAR for y in years):
        is_forecast = True

    is_historical = not is_current and not is_forecast and any(y < CURRENT_REFERENCE_YEAR for y in years)

    return {
        "is_current": is_current,
        "is_forecast": is_forecast,
        "is_historical": is_historical
    }

def compare_temporal(
    claim_text: str,
    evidence_text: str,
    evidence_pub_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Compares claim temporal context against evidence temporal context and publication dates.
    Returns deterministic temporal findings.
    """
    claim_dates = parse_dates_and_periods(claim_text)
    evidence_dates = parse_dates_and_periods(evidence_text)

    claim_intent = detect_temporal_intent(claim_text)
    evidence_intent = detect_temporal_intent(evidence_text)

    # Check publication date of evidence
    pub_year = None
    if evidence_pub_date:
        pub_dates = parse_dates_and_periods(evidence_pub_date)
        if pub_dates:
            pub_year = pub_dates[0].get("year")

    # 1. Unknown publication date / missing dates
    if not claim_dates and not evidence_dates and not pub_year and not claim_intent["is_current"]:
        return {
            "finding": "temporal_context_unknown",
            "explanation": "No date context found in claim or evidence"
        }

    c_date = claim_dates[0] if claim_dates else {}
    e_date = evidence_dates[0] if evidence_dates else {}

    c_year = c_date.get("year")
    e_year = e_date.get("year") or pub_year

    c_q = c_date.get("quarter")
    e_q = e_date.get("quarter")

    c_period = c_date.get("period_type", "unknown")
    e_period = e_date.get("period_type", "unknown")

    # 2. Forecast vs Actual handling
    if claim_intent["is_forecast"] or evidence_intent["is_forecast"]:
        if claim_intent["is_forecast"] and evidence_intent["is_forecast"]:
            if c_year and e_year and c_year == e_year:
                finding = "forecast_match"
            elif c_year and e_year and c_year != e_year:
                finding = "target_year_mismatch"
            else:
                finding = "forecast_match"
        elif claim_intent["is_forecast"] and not evidence_intent["is_forecast"]:
            finding = "actual_vs_forecast"
        else:
            finding = "forecast_actual_mismatch"

        return {
            "finding": finding,
            "claim_temporal_scope": "forecast",
            "evidence_temporal_scope": "actual" if not evidence_intent["is_forecast"] else "forecast",
            "claim_year": c_year,
            "evidence_year": e_year,
            "explanation": f"Forecast/actual assessment result: {finding}"
        }

    # 3. Current / Stale Evidence handling
    if claim_intent["is_current"]:
        # If evidence is old (e.g. e_year < CURRENT_REFERENCE_YEAR - 1)
        if e_year and e_year < CURRENT_REFERENCE_YEAR - 1:
            return {
                "finding": "stale_evidence",
                "claim_temporal_scope": "current",
                "evidence_period": str(e_year),
                "explanation": f"Stale evidence: claim asserts current state but evidence is from {e_year}"
            }
        else:
            return {
                "finding": "current_state_supported",
                "claim_temporal_scope": "current",
                "evidence_period": str(e_year) if e_year else "recent",
                "explanation": "Evidence aligns with current claim temporal scope"
            }

    # 4. Period / Reporting Period Mismatch (Annual vs Quarterly)
    if c_period != "unknown" and e_period != "unknown" and c_period != e_period:
        if (c_period == "annual" and e_period == "quarterly") or (c_period == "quarterly" and e_period == "annual"):
            return {
                "finding": "period_mismatch",
                "claim_period": c_period,
                "evidence_period": e_period,
                "claim_year": c_year,
                "evidence_year": e_year,
                "explanation": f"Reporting period mismatch: claim is {c_period} while evidence is {e_period}"
            }

    # 5. Year / Quarter comparison
    if c_year and e_year:
        if c_year != e_year:
            return {
                "finding": "year_mismatch",
                "claim_year": c_year,
                "evidence_year": e_year,
                "explanation": f"Year mismatch: claim is for year {c_year} while evidence is for year {e_year}"
            }

        if c_q and e_q and c_q != e_q:
            return {
                "finding": "quarter_mismatch",
                "claim_quarter": f"Q{c_q} {c_year}",
                "evidence_quarter": f"Q{e_q} {e_year}",
                "explanation": f"Quarter mismatch: claim refers to Q{c_q} while evidence refers to Q{e_q}"
            }

        if c_q and e_q and c_q == e_q:
            return {
                "finding": "exact_quarter_match",  # or exact_period_match
                "claim_year": c_year,
                "evidence_year": e_year,
                "explanation": f"Exact quarter match: Q{c_q} {c_year}"
            }

        return {
            "finding": "exact_period_match",
            "claim_year": c_year,
            "evidence_year": e_year,
            "explanation": f"Exact year match: {c_year}"
        }

    return {
        "finding": "compatible_period",
        "claim_year": c_year,
        "evidence_year": e_year,
        "explanation": "Dates appear compatible"
    }

def verify_claim_temporal(claim_data: Dict[str, Any], evidence_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Main temporal verification entrypoint.
    Executes deterministic date/period verification between claim and evidence items.
    """
    claim_text = claim_data.get("claim") or claim_data.get("text") or ""

    if not evidence_items:
        return [{
            "finding": "temporal_context_unknown",
            "explanation": "No evidence records provided for temporal verification"
        }]

    findings = []
    for ev in evidence_items:
        ev_text = (ev.get("snippet") or "") + " " + (ev.get("relevant_text") or "")
        ev_pub_date = ev.get("published_at")

        t_res = compare_temporal(claim_text, ev_text, evidence_pub_date=ev_pub_date)
        t_res["claim_fragment_id"] = claim_data.get("claim_id") or "claim_001"
        t_res["evidence_id"] = ev.get("evidence_id")
        findings.append(t_res)

    return findings
