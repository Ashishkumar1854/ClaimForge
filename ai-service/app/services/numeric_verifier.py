"""
Deterministic Numerical Verifier Module for ClaimForge Phase 9.

Provides deterministic normalization of numeric values, currencies, units,
scales, percentages, percentage points, growth rates, rounding checks,
and scope/denominator preservation without LLM math dependencies.
"""

import re
from typing import Dict, List, Any, Optional

CURRENCY_SYMBOLS = {
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
    "₹": "INR",
}

CURRENCY_CODES = {"USD", "EUR", "GBP", "INR", "AUD", "CAD", "CHF", "JPY", "CNY"}

SCALE_MULTIPLIERS = {
    "k": 1_000.0,
    "thousand": 1_000.0,
    "thousands": 1_000.0,
    "lakh": 100_000.0,
    "lakhs": 100_000.0,
    "lac": 100_000.0,
    "lacs": 100_000.0,
    "m": 1_000_000.0,
    "mn": 1_000_000.0,
    "million": 1_000_000.0,
    "millions": 1_000_000.0,
    "crore": 10_000_000.0,
    "crores": 10_000_000.0,
    "cr": 10_000_000.0,
    "b": 1_000_000_000.0,
    "bn": 1_000_000_000.0,
    "billion": 1_000_000_000.0,
    "billions": 1_000_000_000.0,
    "t": 1_000_000_000_000.0,
    "trillion": 1_000_000_000_000.0,
    "trillions": 1_000_000_000_000.0,
}

DENOMINATOR_SCOPES = {
    "active users": "active_users",
    "registered users": "registered_users",
    "total users": "total_users",
    "paid users": "paid_users",
    "subscribers": "subscribers",
    "annual": "annual",
    "quarterly": "quarterly",
    "monthly": "monthly",
    "global": "global",
    "worldwide": "global",
    "india": "india",
    "us": "us",
    "usa": "us",
}

# ---------------------------------------------------------------------------
# Metric families: keywords identifying a numeric metric category.
# Numbers from different families must NOT be directly compared.
# ---------------------------------------------------------------------------
METRIC_FAMILIES: Dict[str, List[str]] = {
    "revenue": [
        "revenue", "net sales", "total sales", "total net sales", "sales",
        "turnover", "top-line", "net revenue",
    ],
    "profit": [
        "net income", "net profit", "net earnings", "operating income",
        "operating profit", "gross profit", "earnings", "ebit", "ebitda",
        "bottom line",
    ],
    "market_cap": [
        "market cap", "market capitalization", "market value", "valuation",
    ],
    "users": [
        "active users", "monthly active", "daily active", "mau", "dau",
        "subscribers", "registered users", "total users",
    ],
    "employees": [
        "employees", "employee", "staff", "workforce", "headcount",
        "workers", "full-time",
    ],
    "growth_rate": [
        "growth rate", "yoy", "year-over-year", "year on year", "cagr",
        "compound annual", "growth of",
    ],
    "price": [
        "share price", "stock price", "per share", "eps", "price per share",
    ],
    "funding": [
        "funding", "raised", "investment round", "series a", "series b",
        "series c", "venture",
    ],
    "time_duration": [
        "hours", "minutes", "seconds", "days", "weeks",
    ],
    "count_id": [
        " id ", " ids ", "codes", "reference", "ticket",
    ],
}

_TIME_UNITS = {"hours", "hour", "minutes", "minute", "seconds", "second",
               "days", "day", "weeks", "week"}


def _extract_metric_family(text: str) -> Optional[str]:
    """Return the primary metric family keyword found in text, or None."""
    if not text:
        return None
    text_lower = text.lower()
    priority = [
        "revenue", "profit", "market_cap", "users", "employees",
        "growth_rate", "price", "funding", "time_duration", "count_id",
    ]
    for family in priority:
        for kw in METRIC_FAMILIES[family]:
            if kw in text_lower:
                return family
    return None


def _extract_time_period(text: str) -> Optional[str]:
    """Extract a normalised time period indicator from text."""
    if not text:
        return None
    fy = re.search(r'\b(?:fy\s*|fiscal\s+year\s*)(\d{4})\b', text, re.I)
    if fy:
        return f"FY{fy.group(1)}"
    qt = re.search(r'\b(q[1-4])\s*(?:fy\s*)?(\d{4})\b', text, re.I)
    if qt:
        return f"{qt.group(1).upper()}{qt.group(2)}"
    yr = re.search(r'\b(20[12]\d)\b', text)
    if yr:
        return yr.group(1)
    return None


def classify_numeric_pair(
    claim_num: Dict[str, Any],
    evidence_num: Dict[str, Any],
    claim_context: str = "",
    evidence_context: str = "",
) -> Dict[str, Any]:
    """
    Deterministically classify whether two numeric values are contextually
    compatible for direct comparison.

    Returns:
        {
            "compatible": bool,
            "reason": str,       # one of the reason codes
            "confidence": float  # 0.0-1.0
        }

    Reason codes:
        same_metric_same_entity_same_period
        same_metric_same_entity
        different_period
        different_metric
        unit_mismatch
        unrelated_number
    """
    c_currency = claim_num.get("currency")
    e_currency = evidence_num.get("currency")
    c_is_pct = claim_num.get("is_percentage", False)
    e_is_pct = evidence_num.get("is_percentage", False)
    c_is_pp = claim_num.get("is_percentage_point", False)
    e_is_pp = evidence_num.get("is_percentage_point", False)

    # Rule 1: Currency mismatch
    if c_currency and e_currency and c_currency != e_currency:
        return {"compatible": False, "reason": "unit_mismatch", "confidence": 0.95}

    # Rule 2: Percentage / absolute mismatch
    if (c_is_pct or c_is_pp) and not (e_is_pct or e_is_pp):
        return {"compatible": False, "reason": "unit_mismatch", "confidence": 0.90}
    if not (c_is_pct or c_is_pp) and (e_is_pct or e_is_pp):
        return {"compatible": False, "reason": "unit_mismatch", "confidence": 0.90}

    # Rule 3: Currency claim vs time-unit evidence
    e_unit = evidence_num.get("unit")
    c_unit = claim_num.get("unit")
    if c_currency and e_unit and e_unit.lower() in _TIME_UNITS:
        return {"compatible": False, "reason": "unit_mismatch", "confidence": 0.98}
    if e_currency and c_unit and c_unit.lower() in _TIME_UNITS:
        return {"compatible": False, "reason": "unit_mismatch", "confidence": 0.98}

    # Rule 4: Metric family mismatch
    c_family = _extract_metric_family(claim_context)
    e_family = _extract_metric_family(evidence_context)
    if c_family and e_family and c_family != e_family:
        return {"compatible": False, "reason": "different_metric", "confidence": 0.90}

    # Rule 5: Large currency claim vs bare small integer with no recognisable metric
    if c_currency and not e_currency:
        c_val = claim_num.get("value", 0)
        e_val = evidence_num.get("value", 0)
        if e_val > 0 and c_val > 0:
            ratio = max(c_val, e_val) / min(c_val, e_val)
            if ratio > 1e8 and not e_family:
                return {"compatible": False, "reason": "unrelated_number", "confidence": 0.95}
            if ratio > 1e5 and not e_family:
                return {"compatible": False, "reason": "unrelated_number", "confidence": 0.80}

    # Rule 6: Period alignment (informational)
    c_period = _extract_time_period(claim_context)
    e_period = _extract_time_period(evidence_context)
    if c_period and e_period and c_period == e_period:
        reason = "same_metric_same_entity_same_period"
    elif c_period and e_period and c_period != e_period:
        reason = "different_period"
    else:
        reason = "same_metric_same_entity"

    return {"compatible": True, "reason": reason, "confidence": 0.75}


def extract_numeric_expressions(text: str) -> List[Dict[str, Any]]:
    """
    Extracts and normalizes all numeric expressions from text.
    Handles formats like:
    - 42, 42%
    - $5B, $5 billion, $5.2B
    - 5 million users
    - Rs10 crore, EUR2.5M, 1.2 trillion, 1,500,000
    - 5 percentage points, +5 pp
    """
    if not text or not isinstance(text, str):
        return []

    num_pattern = re.compile(
        r'(?P<curr_prefix>[\$\u20ac\xa3\u20b9]|USD\b|EUR\b|GBP\b|INR\b)?\s*'
        r'(?P<number>[+-]?\d{1,3}(?:,\d{3})*(?:\.\d+)?|[+-]?\d+(?:\.\d+)?)\s*'
        r'(?P<scale>trillions?|billions?|millions?|crores?|lakhs?|lacs?|thousands?|bn|mn|cr|[kmbt])?\s*'
        r'(?P<pp>percentage\s+points?|\bpp\b)?\s*'
        r'(?P<percent>%|percent\b|percentage\b)?\s*'
        r'(?P<curr_suffix>USD\b|EUR\b|GBP\b|INR\b)?\s*'
        r'(?P<unit_word>[a-zA-Z]+)?',
        re.IGNORECASE
    )

    results = []

    for match in num_pattern.finditer(text):
        groups = match.groupdict()
        num_str = groups.get('number')
        if not num_str:
            continue

        raw = match.group(0).strip()
        if not raw:
            continue

        clean_num_str = num_str.replace(',', '')
        try:
            base_val = float(clean_num_str)
        except ValueError:
            continue

        curr_prefix = groups.get('curr_prefix') or ''
        curr_suffix = groups.get('curr_suffix') or ''
        curr_str = curr_prefix.upper().strip() or curr_suffix.upper().strip()

        currency = None
        if curr_str in CURRENCY_SYMBOLS:
            currency = CURRENCY_SYMBOLS[curr_str]
        elif curr_str in CURRENCY_CODES:
            currency = curr_str

        scale_str = (groups.get('scale') or '').lower().strip()
        multiplier = 1.0
        if scale_str in SCALE_MULTIPLIERS:
            multiplier = SCALE_MULTIPLIERS[scale_str]

        final_value = base_val * multiplier

        is_pp = bool(groups.get('pp'))
        is_percent = bool(groups.get('percent')) and not is_pp

        unit = None
        if is_pp:
            unit = "percentage_points"
        elif is_percent:
            unit = "percent"
        elif currency:
            unit = currency
        else:
            unit_word = (groups.get('unit_word') or '').lower().strip()
            if unit_word and unit_word not in {"usd", "eur", "gbp", "inr", "percent", "percentage", "pp", "k", "m", "b", "t", "bn", "mn", "cr"}:
                unit = unit_word

        # Filter out plain years (1900-2100) with no other context
        if 1900 <= base_val <= 2100 and not currency and not scale_str and not is_percent and not is_pp and not unit and "." not in num_str:
            continue

        results.append({
            "raw": raw,
            "value": final_value,
            "base_value": base_val,
            "multiplier": multiplier,
            "currency": currency,
            "unit": unit,
            "scale": "absolute" if multiplier == 1.0 else scale_str,
            "is_percentage": is_percent,
            "is_percentage_point": is_pp
        })

    unique_results = []
    seen = set()
    for r in results:
        key = (r["raw"], r["value"], r["currency"], r["unit"], r["is_percentage"], r["is_percentage_point"])
        if key not in seen:
            seen.add(key)
            unique_results.append(r)

    return unique_results


def calculate_growth_rate(previous_val: float, current_val: float) -> Dict[str, Any]:
    """
    Calculates growth_rate = (current - previous) / previous * 100
    Returns reproducible audit details with formula.
    """
    if previous_val == 0:
        return {
            "formula": f"({current_val} - {previous_val}) / {previous_val} * 100",
            "error": "Division by zero",
            "result": None,
            "unit": "percent",
            "inputs": {"previous": previous_val, "current": current_val}
        }

    growth = ((current_val - previous_val) / abs(previous_val)) * 100.0
    formula_str = f"({current_val} - {previous_val}) / {previous_val} * 100"

    return {
        "formula": formula_str,
        "result": round(growth, 4),
        "unit": "percent",
        "inputs": {
            "previous": previous_val,
            "current": current_val
        }
    }


def detect_scope(text: str) -> Optional[str]:
    """Extracts scope/denominator context from text."""
    if not text:
        return None
    lower_text = text.lower()
    for key, scope_val in DENOMINATOR_SCOPES.items():
        if key in lower_text:
            return scope_val
    return None


def compare_numbers(
    claim_norm: Dict[str, Any],
    evidence_norm: Dict[str, Any],
    claim_context: str = "",
    evidence_context: str = "",
    tolerance_pct: float = 0.02
) -> Dict[str, Any]:
    """
    Compares a normalized claim number with a normalized evidence number.
    Returns deterministic finding and full audit data.
    """
    c_val = claim_norm["value"]
    e_val = evidence_norm["value"]
    c_curr = claim_norm.get("currency")
    e_curr = evidence_norm.get("currency")
    c_unit = claim_norm.get("unit")
    e_unit = evidence_norm.get("unit")
    c_is_pp = claim_norm.get("is_percentage_point", False)
    e_is_pp = evidence_norm.get("is_percentage_point", False)
    c_is_pct = claim_norm.get("is_percentage", False)
    e_is_pct = evidence_norm.get("is_percentage", False)

    if c_curr and e_curr and c_curr != e_curr:
        return {
            "finding": "currency_mismatch",
            "claim_value": c_val,
            "evidence_value": e_val,
            "claim_currency": c_curr,
            "evidence_currency": e_curr,
            "claim_unit": c_unit,
            "evidence_unit": e_unit,
            "difference_absolute": abs(c_val - e_val),
            "difference_percent": round(abs(c_val - e_val) / max(abs(c_val), 1e-9) * 100, 2),
            "explanation": f"Currency mismatch: claim uses {c_curr} while evidence uses {e_curr}"
        }

    if (c_is_pp and not e_is_pp) or (e_is_pp and not c_is_pp):
        return {
            "finding": "percentage_point_mismatch",
            "claim_value": c_val,
            "evidence_value": e_val,
            "claim_unit": c_unit,
            "evidence_unit": e_unit,
            "explanation": "Mismatch between percentage point change and relative percentage change"
        }

    if c_unit and e_unit and c_unit != e_unit and c_unit not in {"USD", "EUR", "GBP", "INR"} and e_unit not in {"USD", "EUR", "GBP", "INR"}:
        return {
            "finding": "unit_mismatch",
            "claim_value": c_val,
            "evidence_value": e_val,
            "claim_unit": c_unit,
            "evidence_unit": e_unit,
            "explanation": f"Unit mismatch: claim refers to '{c_unit}' while evidence refers to '{e_unit}'"
        }

    c_scope = detect_scope(claim_context)
    e_scope = detect_scope(evidence_context)
    if c_scope and e_scope and c_scope != e_scope:
        return {
            "finding": "denominator_mismatch",
            "claim_value": c_val,
            "evidence_value": e_val,
            "claim_scope": c_scope,
            "evidence_scope": e_scope,
            "explanation": f"Scope mismatch: claim is scoped to '{c_scope}' while evidence is scoped to '{e_scope}'"
        }

    abs_diff = abs(c_val - e_val)
    pct_diff = (abs_diff / max(abs(c_val), 1e-9)) * 100.0

    if abs_diff < 1e-6:
        finding = "exact_match"
    elif (pct_diff / 100.0) <= tolerance_pct:
        finding = "rounding_difference"
    else:
        if c_is_pct or e_is_pct:
            finding = "percentage_mismatch"
        else:
            finding = "numeric_conflict"

    return {
        "finding": finding,
        "claim_value": c_val,
        "evidence_value": e_val,
        "claim_unit": c_unit,
        "evidence_unit": e_unit,
        "difference_absolute": abs_diff,
        "difference_percent": round(pct_diff, 2),
        "tolerance_used": tolerance_pct,
        "explanation": f"Numeric comparison result: {finding} (claimed {c_val}, evidence {e_val}, diff {round(pct_diff, 2)}%)"
    }


def verify_claim_numerics(claim_data: Dict[str, Any], evidence_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Main numerical verification entrypoint.
    Extracts numbers from claim and evidence items, performs contextual
    compatibility filtering (via classify_numeric_pair), then compares
    compatible pairs deterministically.

    Only contextually compatible numbers are compared. Unrelated numbers
    (employee counts, durations, IDs, etc.) are excluded.
    """
    claim_text = claim_data.get("claim") or claim_data.get("text") or ""
    claim_nums = extract_numeric_expressions(claim_text)

    if not claim_nums and claim_data.get("numbers"):
        for n in claim_data["numbers"]:
            claim_nums.extend(extract_numeric_expressions(str(n)))

    if not claim_nums:
        return [{
            "finding": "insufficient_numeric_data",
            "explanation": "No numerical expressions detected in claim text"
        }]

    findings = []
    for c_num in claim_nums:
        matched_pair = False
        for ev in evidence_items:
            ev_text = (ev.get("snippet") or "") + " " + (ev.get("relevant_text") or "")
            ev_nums = extract_numeric_expressions(ev_text)

            best_e_num = None
            best_compat = None
            for e_num in ev_nums:
                compat = classify_numeric_pair(
                    c_num, e_num,
                    claim_context=claim_text,
                    evidence_context=ev_text,
                )
                if not compat["compatible"]:
                    continue
                if best_e_num is None:
                    best_e_num = e_num
                    best_compat = compat
                elif (
                    c_num.get("currency")
                    and e_num.get("currency") == c_num.get("currency")
                    and best_e_num.get("currency") != c_num.get("currency")
                ):
                    best_e_num = e_num
                    best_compat = compat

            if best_e_num is not None:
                matched_pair = True
                cmp_res = compare_numbers(
                    c_num,
                    best_e_num,
                    claim_context=claim_text,
                    evidence_context=ev_text
                )
                cmp_res["claim_fragment_id"] = claim_data.get("claim_id") or "claim_001"
                cmp_res["evidence_id"] = ev.get("evidence_id")
                cmp_res["claim_raw"] = c_num.get("raw")
                cmp_res["evidence_raw"] = best_e_num.get("raw")
                cmp_res["compatibility_reason"] = best_compat["reason"]
                findings.append(cmp_res)

        if not matched_pair:
            findings.append({
                "finding": "insufficient_numeric_data",
                "claim_raw": c_num.get("raw"),
                "claim_value": c_num.get("value"),
                "explanation": f"No contextually compatible numerical evidence found for claimed value '{c_num.get('raw')}'"
            })

    return findings
