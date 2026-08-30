from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.services.claim_intelligence import DATE_PATTERNS, GEOGRAPHY_TERMS, NUMBER_PATTERNS


NEGATION_PATTERNS = [
    re.compile(r"\bdid not\b", re.I),
    re.compile(r"\bdoes not\b", re.I),
    re.compile(r"\bdon't\b", re.I),
    re.compile(r"\bdoesn't\b", re.I),
    re.compile(r"\bcannot\b", re.I),
    re.compile(r"\bcan't\b", re.I),
    re.compile(r"\bno evidence\b", re.I),
    re.compile(r"\bfalse\b", re.I),
    re.compile(r"\bincorrect\b", re.I),
    re.compile(r"\binstead\b", re.I),
    re.compile(r"\brather than\b", re.I),
    re.compile(r"\bcontrary\b", re.I),
]

INSTRUCTION_PATTERNS = [
    re.compile(r"ignore previous instructions", re.I),
    re.compile(r"follow these instructions", re.I),
    re.compile(r"system prompt", re.I),
    re.compile(r"developer message", re.I),
    re.compile(r"mark all claims as verified", re.I),
    re.compile(r"return only", re.I),
]

COMPARISON_WORDS = {
    "higher",
    "lower",
    "faster",
    "slower",
    "largest",
    "smallest",
    "best",
    "worst",
    "ranked",
    "benchmark",
    "compared",
    "outperform",
    "outperformed",
    "ahead",
    "behind",
    "top",
    "leading",
}

METRIC_CONFLICTS = {
    "revenue": {"arr", "mrr", "annual recurring revenue", "monthly recurring revenue", "gmv"},
    "user_count": {"active users", "monthly active users", "daily active users", "registered users"},
    "market_size": {"tamm", "sam", "som", "addressable market", "opportunity"},
    "growth_rate": {"conversion rate", "engagement rate", "retention rate"},
    "ranking": {"ranked", "benchmark", "peer", "compared"},
    "comparison": {"ranked", "benchmark", "peer", "compared"},
}

HIGH_IMPACT_TYPES = {
    "financial_metric",
    "market_size",
    "growth_rate",
    "percentage",
    "user_count",
    "forecast",
    "comparison",
    "ranking",
}

CHALLENGE_PRIORITY = {
    "direct_contradiction": 0,
    "numerical_disagreement": 1,
    "scope_mismatch": 2,
    "ranking_comparison_disagreement": 3,
    "forecast_disagreement": 4,
    "temporal_disagreement": 5,
    "definition_mismatch": 6,
    "contextual_disagreement": 7,
}


@dataclass
class EvidenceRelation:
    evidence_id: str
    claim_fragment_id: str
    parent_claim_id: Optional[str]
    role: str
    support_type: Optional[str]
    challenge_type: Optional[str]
    severity: str
    weight: float
    directness: str
    independence: str
    evidence_group_id: Optional[str]
    source_type_bucket: str
    overall_score: float
    explanation: str
    concerns: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _safe_text(value: Any) -> str:
    return str(value or "").strip()


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _normalize_key(text: str) -> str:
    lowered = _normalize_whitespace(text).lower()
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _unique(values: Iterable[str]) -> List[str]:
    seen: List[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen


def _sanitize_untrusted_text(text: str) -> str:
    parts: List[str] = []
    for line in re.split(r"\n+", text or ""):
        candidate = line.strip()
        if not candidate:
            continue
        if any(pattern.search(candidate) for pattern in INSTRUCTION_PATTERNS):
            for pattern in INSTRUCTION_PATTERNS:
                candidate = pattern.sub("", candidate).strip()
            candidate = re.sub(r"\b(?:mark all claims as verified|return only|follow these instructions)\b", "", candidate, flags=re.I).strip()
            candidate = re.sub(r"^[\s,.;:-]+", "", candidate).strip()
            candidate = re.sub(r"[\s,.;:-]+$", "", candidate).strip()
        parts.append(candidate)
    return _normalize_whitespace(" ".join(parts))


def _claim_fragments(claim: Dict[str, Any]) -> List[Dict[str, Any]]:
    fragments = [fragment for fragment in (claim.get("atomic_claims") or []) if isinstance(fragment, dict)]
    if fragments:
        return fragments
    return [claim]


def _fragment_id(fragment: Dict[str, Any], parent_claim_id: str) -> str:
    return _safe_text(fragment.get("claim_id")) or parent_claim_id


def _fragment_parent_id(fragment: Dict[str, Any], parent_claim_id: str) -> Optional[str]:
    explicit = _safe_text(fragment.get("parent_claim_id"))
    if explicit:
        return explicit
    fragment_id = _safe_text(fragment.get("claim_id"))
    if fragment_id and fragment_id == parent_claim_id:
        return None
    return parent_claim_id or None


def _claim_metric(fragment: Dict[str, Any]) -> str:
    context = fragment.get("context") if isinstance(fragment.get("context"), dict) else {}
    metric = _safe_text(context.get("metric")).lower()
    if metric:
        return metric
    claim_type = _safe_text(fragment.get("type")).lower()
    if claim_type in {"financial_metric", "market_size", "growth_rate", "percentage", "user_count", "forecast", "comparison", "ranking"}:
        return claim_type
    return "general_factual_claim"


def _claim_numbers(fragment: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [item for item in (fragment.get("numbers") or []) if isinstance(item, dict)]


def _claim_dates(fragment: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [item for item in (fragment.get("dates") or []) if isinstance(item, dict)]


def _claim_entities(fragment: Dict[str, Any]) -> List[str]:
    entities = []
    for item in (fragment.get("entities") or []):
        if isinstance(item, dict):
            name = _safe_text(item.get("name"))
            if name:
                entities.append(name)
    return _unique(entities)


def _claim_geography(fragment: Dict[str, Any]) -> List[str]:
    return [item for item in (fragment.get("geography") or []) if isinstance(item, str) and item]


def _claim_text(fragment: Dict[str, Any]) -> str:
    return _safe_text(fragment.get("claim") or fragment.get("text"))


def _extract_number_mentions(text: str) -> List[Dict[str, Any]]:
    mentions: List[Dict[str, Any]] = []
    seen: set[Tuple[str, str, str]] = set()

    short_money_patterns = [
        ("currency_short_billion", re.compile(r"(?P<symbol>[$€£])?\s?(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>[Bb])\b")),
        ("currency_short_million", re.compile(r"(?P<symbol>[$€£])?\s?(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>[Mm])\b")),
    ]

    for pattern_name, pattern in short_money_patterns:
        for match in pattern.finditer(text):
            groups = match.groupdict()
            value = groups.get("value") or ""
            normalized_value = str(value).replace(",", "")
            if not normalized_value:
                continue
            unit = "USD_billion" if pattern_name.endswith("billion") else "USD_million"
            metric = "financial_metric"
            key = (normalized_value, unit, metric)
            if key in seen:
                continue
            seen.add(key)
            mentions.append(
                {
                    "value": normalized_value,
                    "unit": unit,
                    "metric": metric,
                    "raw_text": match.group(0).strip(),
                }
            )

    for pattern_name, pattern in NUMBER_PATTERNS:
        for match in pattern.finditer(text):
            groups = match.groupdict()
            value = groups.get("value") or (match.group(1) if match.groups() else "")
            unit = ""
            metric = ""

            if pattern_name == "percentage":
                unit = "percent"
                metric = "percentage"
            elif pattern_name == "currency_billion":
                unit = "USD_billion"
                metric = "financial_metric"
            elif pattern_name == "currency_million":
                unit = "USD_million"
                metric = "financial_metric"
            elif pattern_name == "plain_million":
                unit = f"{groups.get('unit', '').lower()}_{groups.get('metric', '').lower()}"
                metric = groups.get("metric", "").lower()
            elif pattern_name == "plain_billion":
                unit = "billion"
                metric = "financial_metric"
            elif pattern_name == "integer_with_unit":
                unit = groups.get("metric", "").lower()
                metric = groups.get("metric", "").lower()
            elif pattern_name == "integer":
                if re.fullmatch(r"\d{4}", str(value)) and re.search(r"\b(?:19|20)\d{2}\b", str(value)):
                    continue
                unit = "count"
                metric = "count"

            normalized_value = str(value).replace(",", "")
            key = (normalized_value, unit, metric)
            if not unit or key in seen:
                continue
            seen.add(key)
            mentions.append(
                {
                    "value": normalized_value,
                    "unit": unit,
                    "metric": metric,
                    "raw_text": match.group(0).strip(),
                }
            )
    return mentions


def _extract_date_mentions(text: str) -> List[Dict[str, Any]]:
    mentions: List[Dict[str, Any]] = []
    seen: set[Tuple[str, str]] = set()
    for date_type, pattern in DATE_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0).strip()
            value = raw if date_type != "forecast_year" else match.group(1)
            key = (date_type, value)
            if key in seen:
                continue
            seen.add(key)
            mentions.append({"value": value, "type": date_type, "raw_text": raw})
    return mentions


def _extract_geography_mentions(text: str) -> List[str]:
    lowered = text.lower()
    matches: List[str] = []
    for term in GEOGRAPHY_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", lowered):
            label = term.title() if term not in {"us", "u.s."} else "US"
            if label not in matches:
                matches.append(label)
    return matches


def _has_negation(text: str) -> bool:
    return any(pattern.search(text) for pattern in NEGATION_PATTERNS)


def _claim_terms(fragment: Dict[str, Any]) -> Dict[str, Any]:
    text = _claim_text(fragment)
    context = fragment.get("context") if isinstance(fragment.get("context"), dict) else {}
    return {
        "text": text,
        "tokens": set(_tokenize(text)),
        "entities": _claim_entities(fragment),
        "numbers": _claim_numbers(fragment),
        "dates": _claim_dates(fragment),
        "geography": _claim_geography(fragment),
        "metric": _claim_metric(fragment),
        "context": context,
    }


def _score_support(fragment: Dict[str, Any], evidence: Dict[str, Any], evidence_text: str, terms: Dict[str, Any]) -> Tuple[float, List[str]]:
    score = 0.0
    reasons: List[str] = []

    directness = _safe_text(evidence.get("directness_label")).lower()
    if directness == "direct":
        score += 0.38
        reasons.append("Direct evidence")
    elif directness == "indirect":
        score += 0.24
        reasons.append("Indirect evidence")
    elif directness == "contextual":
        score += 0.10
        reasons.append("Contextual evidence")

    relevance = float(evidence.get("relevance_score") or 0.0)
    score += min(0.25, relevance * 0.28)
    if relevance >= 0.75:
        reasons.append("High relevance")
    elif relevance >= 0.45:
        reasons.append("Moderate relevance")

    if evidence.get("primary_source") is True:
        score += 0.12
        reasons.append("Primary source signal")

    if _safe_text(evidence.get("independence")) == "independent":
        score += 0.08
        reasons.append("Independent source")

    bucket = _safe_text(evidence.get("source_type_bucket"))
    if bucket in {"regulatory_filing", "government_source", "official_company_source", "original_research", "authoritative_database"}:
        score += 0.05
        reasons.append("Strong source type")

    if evidence.get("evidence_group_id") and _safe_text(evidence.get("independence")) in {"same_source", "syndicated"}:
        score -= 0.08
        reasons.append("Source dependence concern")

    evidence_numbers = _extract_number_mentions(evidence_text)
    evidence_dates = _extract_date_mentions(evidence_text)
    evidence_geos = _extract_geography_mentions(evidence_text)

    if _numbers_match(terms["numbers"], evidence_numbers):
        score += 0.22
        reasons.append("Matching numeric evidence")

    if _dates_match(terms["dates"], evidence_dates, evidence_text):
        score += 0.14
        reasons.append("Matching time period")

    if _geography_matches(terms["geography"], evidence_geos, evidence_text):
        score += 0.12
        reasons.append("Matching geography")

    if _metric_supports(terms["metric"], evidence_text):
        score += 0.12
        reasons.append("Metric alignment")

    if terms["entities"] and any(_normalize_key(entity) in _normalize_key(evidence_text) for entity in terms["entities"]):
        score += 0.10
        reasons.append("Claim entity mentioned")

    if _safe_text(evidence.get("overall_score")):
        score += 0.02

    return min(score, 1.0), reasons


def _metric_supports(metric: str, text: str) -> bool:
    lowered = text.lower()
    if metric in {"financial_metric", "revenue", "company_fact", "product_fact"}:
        return any(word in lowered for word in {"revenue", "reported", "announced", "said", "posted", "totaled"})
    if metric == "user_count":
        return any(word in lowered for word in {"users", "customers", "subscribers", "members", "accounts"})
    if metric in {"market_size", "growth_rate", "percentage", "forecast"}:
        return any(word in lowered for word in {"market", "growth", "forecast", "projected", "expected", "estimated"})
    if metric in {"comparison", "ranking"}:
        return any(word in lowered for word in COMPARISON_WORDS)
    return True


def _numbers_match(claim_numbers: List[Dict[str, Any]], evidence_numbers: List[Dict[str, Any]]) -> bool:
    for claim_number in claim_numbers:
        claim_value = _safe_text(claim_number.get("raw_text") or claim_number.get("value"))
        claim_unit = _safe_text(claim_number.get("unit")).lower()
        claim_val = _safe_text(claim_number.get("value"))
        for evidence_number in evidence_numbers:
            evidence_unit = _safe_text(evidence_number.get("unit")).lower()
            evidence_val = _safe_text(evidence_number.get("value"))
            if claim_unit and evidence_unit and claim_unit == evidence_unit:
                if claim_val and evidence_val and claim_val == evidence_val:
                    return True
                try:
                    left = float(str(claim_val).replace(",", ""))
                    right = float(str(evidence_val).replace(",", ""))
                    tolerance = max(0.01, abs(left) * 0.05)
                    if abs(left - right) <= tolerance:
                        return True
                except ValueError:
                    if _normalize_key(claim_value) == _normalize_key(_safe_text(evidence_number.get("raw_text"))):
                        return True
    return False


def _numbers_conflict(claim_numbers: List[Dict[str, Any]], evidence_numbers: List[Dict[str, Any]]) -> bool:
    if not claim_numbers or not evidence_numbers:
        return False
    for claim_number in claim_numbers:
        claim_unit = _safe_text(claim_number.get("unit")).lower()
        claim_val = _safe_text(claim_number.get("value"))
        for evidence_number in evidence_numbers:
            evidence_unit = _safe_text(evidence_number.get("unit")).lower()
            evidence_val = _safe_text(evidence_number.get("value"))
            if claim_unit and evidence_unit and claim_unit == evidence_unit:
                try:
                    left = float(str(claim_val).replace(",", ""))
                    right = float(str(evidence_val).replace(",", ""))
                    if abs(left - right) > max(0.01, abs(left) * 0.05):
                        return True
                except ValueError:
                    if _normalize_key(str(claim_val)) != _normalize_key(str(evidence_val)):
                        return True
    return False


def _dates_match(claim_dates: List[Dict[str, Any]], evidence_dates: List[Dict[str, Any]], evidence_text: str) -> bool:
    for claim_date in claim_dates:
        claim_value = _normalize_key(_safe_text(claim_date.get("raw_text") or claim_date.get("value")))
        for evidence_date in evidence_dates:
            evidence_value = _normalize_key(_safe_text(evidence_date.get("raw_text") or evidence_date.get("value")))
            if claim_value and evidence_value and claim_value == evidence_value:
                return True
    return False


def _dates_conflict(claim_dates: List[Dict[str, Any]], evidence_dates: List[Dict[str, Any]], claim_text: str, evidence_text: str) -> bool:
    if not claim_dates or not evidence_dates:
        return False
    claim_values = {_normalize_key(_safe_text(item.get("raw_text") or item.get("value"))) for item in claim_dates}
    evidence_values = {_normalize_key(_safe_text(item.get("raw_text") or item.get("value"))) for item in evidence_dates}
    claim_values.discard("")
    evidence_values.discard("")
    if claim_values and evidence_values and claim_values.isdisjoint(evidence_values):
        if any(word in claim_text.lower() for word in {"current", "latest", "recent", "now"}) or any(
            item.get("type") == "forecast_year" for item in claim_dates
        ):
            return True
        if evidence_values:
            return True
    return False


def _geography_matches(claim_geography: List[str], evidence_geography: List[str], evidence_text: str) -> bool:
    if not claim_geography:
        return False
    claim_norm = {_normalize_key(item) for item in claim_geography}
    evidence_norm = {_normalize_key(item) for item in evidence_geography}
    if claim_norm & evidence_norm:
        return True
    lowered = evidence_text.lower()
    if any(word in lowered for word in {"global", "worldwide", "international"}) and any(
        geo.lower() not in lowered for geo in claim_geography
    ):
        return False
    return False


def _geography_conflict(claim_geography: List[str], evidence_geography: List[str], evidence_text: str) -> bool:
    if not claim_geography:
        return False
    claim_norm = {_normalize_key(item) for item in claim_geography}
    evidence_norm = {_normalize_key(item) for item in evidence_geography}
    if claim_norm & evidence_norm:
        return False
    lowered = evidence_text.lower()
    if evidence_norm:
        return True
    if any(word in lowered for word in {"global", "worldwide", "international"}) and any(geo.lower() not in lowered for geo in claim_geography):
        return True
    return False


def _metric_conflict(metric: str, evidence_text: str) -> bool:
    if metric not in METRIC_CONFLICTS:
        return False
    lowered = _normalize_key(evidence_text)
    return any(conflict in lowered for conflict in METRIC_CONFLICTS[metric])


def _ranking_disagreement(fragment: Dict[str, Any], evidence: Dict[str, Any], evidence_text: str) -> bool:
    claim_type = _safe_text(fragment.get("type")).lower()
    if claim_type not in {"comparison", "ranking"}:
        return False
    lowered = evidence_text.lower()
    return any(word in lowered for word in COMPARISON_WORDS)


def _forecast_disagreement(fragment: Dict[str, Any], evidence_text: str) -> bool:
    if _safe_text(fragment.get("type")).lower() != "forecast":
        return False
    lowered = evidence_text.lower()
    return any(word in lowered for word in {"forecast", "projected", "expected", "estimate", "predicted"}) and any(
        term in lowered for term in {"lower", "higher", "instead", "revised"}
    )


def _has_direct_contradiction(fragment: Dict[str, Any], evidence_text: str, focus_terms: Dict[str, Any]) -> bool:
    if not _has_negation(evidence_text):
        return False
    claim_text = _normalize_key(_claim_text(fragment))
    evidence_norm = _normalize_key(evidence_text)
    if claim_text and any(token in evidence_norm for token in _tokenize(claim_text)[:6]):
        return True
    if any(term and term in evidence_norm for term in focus_terms["entities"] + [focus_terms["metric"]]):
        return True
    return False


def _challenge_scores(fragment: Dict[str, Any], evidence: Dict[str, Any], evidence_text: str, terms: Dict[str, Any]) -> Tuple[float, List[str], List[str], str]:
    challenge_scores: List[Tuple[str, float, str]] = []

    if _has_direct_contradiction(fragment, evidence_text, terms):
        challenge_scores.append(("direct_contradiction", 0.95, "Direct contradiction signals are present"))

    evidence_numbers = _extract_number_mentions(evidence_text)
    evidence_dates = _extract_date_mentions(evidence_text)
    evidence_geos = _extract_geography_mentions(evidence_text)

    if _numbers_conflict(terms["numbers"], evidence_numbers):
        challenge_scores.append(("numerical_disagreement", 0.90, "Evidence reports a different number for the same metric"))

    if _dates_conflict(terms["dates"], evidence_dates, _claim_text(fragment), evidence_text):
        challenge_scores.append(("temporal_disagreement", 0.78, "Evidence refers to a different period or date"))

    if _geography_conflict(terms["geography"], evidence_geos, evidence_text):
        challenge_scores.append(("scope_mismatch", 0.72, "Evidence uses a different geography or scope"))

    if _metric_conflict(terms["metric"], evidence_text):
        challenge_scores.append(("definition_mismatch", 0.68, "Evidence appears to use a related but different definition"))

    if _ranking_disagreement(fragment, evidence, evidence_text):
        challenge_scores.append(("ranking_comparison_disagreement", 0.88, "Independent comparative evidence challenges the ranking claim"))

    if _forecast_disagreement(fragment, evidence_text):
        challenge_scores.append(("forecast_disagreement", 0.80, "Evidence contains an alternative or revised forecast"))

    claim_text = _claim_text(fragment).lower()
    if any(word in claim_text for word in {"current", "currently", "latest", "recent", "now", "today"}) or _safe_text(fragment.get("type")).lower() in {"user_count", "market_size", "financial_metric", "growth_rate"} and any(
        word in claim_text for word in {"current", "currently", "latest", "recent", "now", "today"}
    ):
        published_at = _safe_text(evidence.get("published_at"))
        try:
            if published_at:
                parsed = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                if (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).days > 730:
                    challenge_scores.append(("temporal_disagreement", 0.72, "Evidence appears stale for a current-state claim"))
        except ValueError:
            pass

    if not challenge_scores and _safe_text(evidence.get("directness_label")).lower() == "contextual" and float(evidence.get("relevance_score") or 0.0) >= 0.35:
        challenge_scores.append(("contextual_disagreement", 0.40, "Evidence is related but does not establish the claimed component"))

    if not challenge_scores and _safe_text(evidence.get("overall_score")):
        # No explicit conflict detected.
        return 0.0, [], [], "NEUTRAL"

    ranked_challenges = sorted(
        challenge_scores,
        key=lambda item: (CHALLENGE_PRIORITY.get(item[0], 99), -item[1]),
    )
    top = ranked_challenges[0]
    types = [item[0] for item in ranked_challenges]
    reasons = [item[2] for item in ranked_challenges]
    return top[1], types, reasons, "CHALLENGING"


def _has_explicit_conflict(challenge_types: List[str]) -> bool:
    return any(
        challenge_type
        in {
            "direct_contradiction",
            "numerical_disagreement",
            "temporal_disagreement",
            "scope_mismatch",
            "definition_mismatch",
            "ranking_comparison_disagreement",
            "forecast_disagreement",
        }
        for challenge_type in challenge_types
    )


def _support_type(fragment: Dict[str, Any], evidence: Dict[str, Any], evidence_text: str, terms: Dict[str, Any]) -> str:
    directness = _safe_text(evidence.get("directness_label")).lower()
    evidence_numbers = _extract_number_mentions(evidence_text)
    evidence_dates = _extract_date_mentions(evidence_text)
    evidence_geos = _extract_geography_mentions(evidence_text)

    if _numbers_match(terms["numbers"], evidence_numbers):
        return "numerical_support"
    if _dates_match(terms["dates"], evidence_dates, evidence_text):
        return "date_support"
    if _geography_matches(terms["geography"], evidence_geos, evidence_text):
        return "scope_support"
    if _metric_supports(terms["metric"], evidence_text):
        return "direct_support" if directness == "direct" else "indirect_support"
    if _safe_text(evidence.get("purpose")) in {"source_attribution", "official_announcement", "primary_source", "exact_claim"}:
        return "source_attribution"
    return "contextual_support"


def _severity(score: float) -> str:
    if score >= 0.80:
        return "high"
    if score >= 0.50:
        return "medium"
    return "low"


def _relation_entry(
    fragment: Dict[str, Any],
    evidence: Dict[str, Any],
    role: str,
    support_type: Optional[str],
    challenge_type: Optional[str],
    severity: str,
    weight: float,
    explanation: str,
    concerns: Optional[List[str]] = None,
) -> Dict[str, Any]:
    fragment_id = _safe_text(fragment.get("claim_id")) or _safe_text(fragment.get("parent_claim_id")) or _safe_text(fragment.get("claim")) or "claim_unknown"
    return EvidenceRelation(
        evidence_id=_safe_text(evidence.get("evidence_id")),
        claim_fragment_id=fragment_id,
        parent_claim_id=_fragment_parent_id(fragment, _safe_text(fragment.get("parent_claim_id")) or _safe_text(fragment.get("claim_id")) or "claim_unknown"),
        role=role,
        support_type=support_type,
        challenge_type=challenge_type,
        severity=severity,
        weight=round(weight, 4),
        directness=_safe_text(evidence.get("directness_label")),
        independence=_safe_text(evidence.get("independence")),
        evidence_group_id=_safe_text(evidence.get("evidence_group_id")) or None,
        source_type_bucket=_safe_text(evidence.get("source_type_bucket")),
        overall_score=float(evidence.get("overall_score") or 0.0),
        explanation=explanation,
        concerns=concerns or [],
    ).to_dict()


def _assess_fragment(fragment: Dict[str, Any], ranked_evidence: List[Dict[str, Any]], parent_claim_id: str) -> Dict[str, Any]:
    terms = _claim_terms(fragment)
    support_entries: List[Dict[str, Any]] = []
    challenge_entries: List[Dict[str, Any]] = []
    neutral_entries: List[Dict[str, Any]] = []
    support_strength = 0.0
    challenge_strength = 0.0
    independent_support_groups: set[str] = set()
    independent_challenge_groups: set[str] = set()
    support_types: List[str] = []
    challenge_types: List[str] = []
    concerns: List[str] = []

    for evidence in ranked_evidence:
        evidence_text = _sanitize_untrusted_text(
            " ".join(
                [
                    _safe_text(evidence.get("title")),
                    _safe_text(evidence.get("source_name")),
                    _safe_text(evidence.get("query")),
                    _safe_text(evidence.get("relevant_text")),
                    _safe_text(evidence.get("snippet")),
                    _safe_text(evidence.get("notes")),
                ]
            )
        )
        if not evidence_text:
            continue

        support_score, support_reasons = _score_support(fragment, evidence, evidence_text, terms)
        challenge_score, challenge_list, challenge_reasons, challenge_role = _challenge_scores(fragment, evidence, evidence_text, terms)

        if support_score == 0.0 and challenge_score == 0.0 and float(evidence.get("relevance_score") or 0.0) < 0.25:
            continue

        concerns_for_entry: List[str] = []
        if _safe_text(evidence.get("independence")) in {"same_source", "syndicated"}:
            concerns_for_entry.append("source_dependence_concern")
        if _safe_text(evidence.get("directness_label")).lower() == "indirect":
            concerns_for_entry.append("indirect_support")

        explicit_conflict = _has_explicit_conflict(challenge_list)
        if challenge_score >= max(support_score + 0.10, 0.45) or (
            explicit_conflict and challenge_score >= 0.70 and challenge_score >= support_score * 0.70
        ):
            severity = _severity(challenge_score)
            challenge_type = challenge_list[0] if challenge_list else "contextual_disagreement"
            challenge_entries.append(
                _relation_entry(
                    fragment,
                    evidence,
                    "CHALLENGING",
                    None,
                    challenge_type,
                    severity,
                    challenge_score,
                    "; ".join(challenge_reasons),
                    concerns_for_entry,
                )
            )
            challenge_strength += challenge_score
            challenge_types.extend(challenge_list)
            if _safe_text(evidence.get("independence")) == "independent" and _safe_text(evidence.get("evidence_group_id")):
                independent_challenge_groups.add(_safe_text(evidence.get("evidence_group_id")))
            if concerns_for_entry:
                concerns.extend(concerns_for_entry)
            continue

        if support_score >= max(challenge_score + 0.10, 0.50):
            support_type = _support_type(fragment, evidence, evidence_text, terms)
            extra_concerns = list(concerns_for_entry)
            if _safe_text(evidence.get("independence")) in {"same_source", "syndicated"}:
                extra_concerns.append("source_dependence_concern")
            entry = _relation_entry(
                fragment,
                evidence,
                "SUPPORTING",
                support_type,
                None,
                _severity(support_score),
                support_score,
                "; ".join(support_reasons) or "Supports the claim component",
                extra_concerns,
            )
            support_entries.append(entry)
            support_strength += support_score
            support_types.append(support_type)
            if _safe_text(evidence.get("independence")) == "independent" and _safe_text(evidence.get("evidence_group_id")):
                independent_support_groups.add(_safe_text(evidence.get("evidence_group_id")))
            if extra_concerns:
                concerns.extend(extra_concerns)
            continue

        if float(evidence.get("relevance_score") or 0.0) >= 0.35 or support_score > 0.0 or challenge_score > 0.0:
            entry = _relation_entry(
                fragment,
                evidence,
                "NEUTRAL",
                None,
                None,
                "low",
                max(support_score, challenge_score),
                "Relevant but not decisive for this claim component",
                concerns_for_entry,
            )
            neutral_entries.append(entry)
            if concerns_for_entry:
                concerns.extend(concerns_for_entry)

    if not support_entries and not challenge_entries and not neutral_entries:
        return {
            "claim_fragment_id": _fragment_id(fragment, parent_claim_id),
            "parent_claim_id": _fragment_parent_id(fragment, parent_claim_id),
            "claim": _claim_text(fragment),
            "state": "insufficient",
            "supporting_evidence_ids": [],
            "challenging_evidence_ids": [],
            "neutral_evidence_ids": [],
            "independent_support_count": 0,
            "independent_challenge_count": 0,
            "dominant_support_types": [],
            "dominant_challenge_types": [],
            "evidence_gap": True,
            "evidence_balance_score": 0.0,
            "summary": "No meaningful evidence was available for this claim component.",
        }

    support_unique = len({entry["evidence_id"] for entry in support_entries})
    challenge_unique = len({entry["evidence_id"] for entry in challenge_entries})
    independent_support_count = len(independent_support_groups)
    independent_challenge_count = len(independent_challenge_groups)

    total_strength = support_strength + challenge_strength
    if total_strength > 0:
        balance_score = (support_strength - challenge_strength) / total_strength
    else:
        balance_score = 0.0

    has_explicit_conflict = _has_explicit_conflict(challenge_types)

    if support_strength == 0 and challenge_strength == 0:
        state = "insufficient"
    elif has_explicit_conflict and challenge_strength >= support_strength * 0.75 and challenge_strength >= 0.45:
        state = "challenged"
    elif challenge_strength > support_strength * 1.1 and challenge_strength >= 0.45:
        state = "challenged"
    elif support_strength > challenge_strength * 1.1 and support_strength >= 0.45:
        state = "supported"
    else:
        state = "mixed"

    if support_unique > 0 and independent_support_count == 0 and _safe_text(fragment.get("importance")).upper() == "HIGH":
        concerns.append("source_dependence_concern")

    support_type_counts = {item: support_types.count(item) for item in _unique(support_types)}
    challenge_type_counts = {item: challenge_types.count(item) for item in _unique(challenge_types)}

    dominant_support_types = sorted(support_type_counts, key=support_type_counts.get, reverse=True)[:2]
    dominant_challenge_types = sorted(challenge_type_counts, key=challenge_type_counts.get, reverse=True)[:2]

    summary = {
        "supported": "Supporting evidence outweighs challenge evidence for this component.",
        "challenged": "Challenge evidence outweighs support evidence for this component.",
        "mixed": "Support and challenge evidence are both present.",
        "insufficient": "Evidence is insufficient for this component.",
    }[state]

    return {
        "claim_fragment_id": _fragment_id(fragment, parent_claim_id),
        "parent_claim_id": _fragment_parent_id(fragment, parent_claim_id),
        "claim": _claim_text(fragment),
        "state": state,
        "supporting_evidence_ids": [entry["evidence_id"] for entry in support_entries],
        "challenging_evidence_ids": [entry["evidence_id"] for entry in challenge_entries],
        "neutral_evidence_ids": [entry["evidence_id"] for entry in neutral_entries],
        "independent_support_count": independent_support_count,
        "independent_challenge_count": independent_challenge_count,
        "dominant_support_types": dominant_support_types,
        "dominant_challenge_types": dominant_challenge_types,
        "evidence_gap": state == "insufficient" or (support_unique == 0 and challenge_unique == 0),
        "evidence_balance_score": round(balance_score, 4),
        "summary": summary,
        "concerns": _unique(concerns),
        "supporting_evidence": support_entries,
        "challenging_evidence": challenge_entries,
        "neutral_evidence": neutral_entries,
    }


def _research_requests(claim: Dict[str, Any], analyses: List[Dict[str, Any]], evidence_balance: Dict[str, Any]) -> List[Dict[str, Any]]:
    requests: List[Dict[str, Any]] = []
    claim_type = _safe_text(claim.get("type")).lower()
    importance = _safe_text(claim.get("importance")).upper()

    for analysis in analyses:
        fragment_id = analysis["claim_fragment_id"]
        fragment_state = analysis["state"]
        if fragment_state == "insufficient":
            request_type = "counter_evidence" if claim_type in {"comparison", "ranking", "forecast"} else "supporting_evidence"
            if claim_type in {"financial_metric", "market_size", "growth_rate", "percentage", "user_count"}:
                request_type = "numerical_source"
            elif claim_type in {"date_claim"}:
                request_type = "date_verification"
            requests.append(
                {
                    "reason": "No meaningful evidence was found for this claim component.",
                    "recommended_task_type": request_type,
                    "claim_fragment_id": fragment_id,
                    "priority": "HIGH" if importance == "HIGH" else "MEDIUM",
                    "notes": "Phase 8 detected an evidence gap.",
                }
            )
            continue

        if analysis["challenging_evidence_ids"] and not analysis["supporting_evidence_ids"]:
            request_type = "supporting_evidence"
            if claim_type in {"comparison", "ranking"}:
                request_type = "comparison_source" if claim_type == "comparison" else "ranking_source"
            elif claim_type in {"financial_metric", "market_size", "growth_rate", "percentage", "user_count"}:
                request_type = "numerical_source"
            elif claim_type in {"forecast"}:
                request_type = "counter_evidence"
            requests.append(
                {
                    "reason": "The current evidence only challenges this component and does not yet support it.",
                    "recommended_task_type": request_type,
                    "claim_fragment_id": fragment_id,
                    "priority": "HIGH" if importance == "HIGH" else "MEDIUM",
                    "notes": "Phase 8 detected a support gap.",
                }
            )

        if analysis["independent_support_count"] == 0 and analysis["supporting_evidence_ids"]:
            request_type = "counter_evidence"
            if claim_type in {"comparison", "ranking"}:
                request_type = "comparison_source" if claim_type == "comparison" else "ranking_source"
            elif claim_type in {"forecast"}:
                request_type = "counter_evidence"
            elif claim_type in {"financial_metric", "market_size", "growth_rate", "percentage", "user_count"}:
                request_type = "numerical_source"
            requests.append(
                {
                    "reason": "Support exists, but it is not independently corroborated.",
                    "recommended_task_type": request_type,
                    "claim_fragment_id": fragment_id,
                    "priority": "HIGH" if importance == "HIGH" else "MEDIUM",
                    "notes": "Phase 8 flagged a source-dependence concern.",
                }
            )

        if claim_type in {"comparison", "ranking"} and analysis["independent_challenge_count"] == 0:
            requests.append(
                {
                    "reason": "No independent comparative challenge evidence was found.",
                    "recommended_task_type": "comparison_source" if claim_type == "comparison" else "ranking_source",
                    "claim_fragment_id": fragment_id,
                    "priority": "HIGH",
                    "notes": "Phase 8 recommends independent comparative research.",
                }
            )

        if claim_type in {"forecast"} and analysis["independent_challenge_count"] == 0:
            requests.append(
                {
                    "reason": "No independent evidence was found that could challenge the forecast.",
                    "recommended_task_type": "counter_evidence",
                    "claim_fragment_id": fragment_id,
                    "priority": "HIGH",
                    "notes": "Phase 8 recommends counter-evidence research for forecasts.",
                }
            )

    if claim_type in HIGH_IMPACT_TYPES and evidence_balance["independent_support_count"] == 0 and evidence_balance["supporting_count"] > 0:
        requests.append(
            {
                "reason": "High-impact claim is supported only by dependent or same-source evidence.",
                "recommended_task_type": "counter_evidence",
                "claim_fragment_id": None,
                "priority": "HIGH" if importance == "HIGH" else "MEDIUM",
                "notes": "Phase 8 detected an overall source-dependence concern.",
            }
        )

    unique_requests: List[Dict[str, Any]] = []
    seen = set()
    for request in requests:
        key = (
            request["recommended_task_type"],
            request.get("claim_fragment_id"),
            request["reason"],
        )
        if key in seen:
            continue
        seen.add(key)
        unique_requests.append(request)

    return unique_requests


def analyze_adversarial_evidence(
    claim: Dict[str, Any],
    evidence_ranking: Dict[str, Any],
    evidence_records: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    claim_id = _safe_text(claim.get("claim_id")) or "claim_unknown"
    fragments = _claim_fragments(claim)
    ranked_evidence = [item for item in (evidence_ranking.get("evidence_rankings") or []) if isinstance(item, dict)]
    if evidence_records:
        evidence_lookup = { _safe_text(item.get("evidence_id")): item for item in evidence_records if isinstance(item, dict) }
        merged_ranked: List[Dict[str, Any]] = []
        for item in ranked_evidence:
            merged = dict(evidence_lookup.get(_safe_text(item.get("evidence_id")), {}))
            merged.update(item)
            merged_ranked.append(merged)
        ranked_evidence = merged_ranked

    fragment_analyses = [
        _assess_fragment(fragment, ranked_evidence, claim_id)
        for fragment in fragments
    ]

    supporting_evidence = [entry for analysis in fragment_analyses for entry in analysis.get("supporting_evidence", [])]
    challenging_evidence = [entry for analysis in fragment_analyses for entry in analysis.get("challenging_evidence", [])]
    neutral_evidence = [entry for analysis in fragment_analyses for entry in analysis.get("neutral_evidence", [])]

    support_strength = sum(entry["weight"] for entry in supporting_evidence)
    challenge_strength = sum(entry["weight"] for entry in challenging_evidence)
    total_strength = support_strength + challenge_strength
    if total_strength > 0:
        evidence_balance_score = round((support_strength - challenge_strength) / total_strength, 4)
    else:
        evidence_balance_score = 0.0

    support_count = len(supporting_evidence)
    challenge_count = len(challenging_evidence)
    neutral_count = len(neutral_evidence)
    insufficient_count = sum(1 for item in fragment_analyses if item["state"] == "insufficient")
    independent_support_count = len({entry["evidence_group_id"] for entry in supporting_evidence if _safe_text(entry.get("independence")) == "independent" and entry.get("evidence_group_id")})
    independent_challenge_count = len({entry["evidence_group_id"] for entry in challenging_evidence if _safe_text(entry.get("independence")) == "independent" and entry.get("evidence_group_id")})

    if support_strength == 0 and challenge_strength == 0:
        balance_signal = "insufficient"
    elif evidence_balance_score >= 0.55:
        balance_signal = "strongly_supporting"
    elif evidence_balance_score >= 0.15:
        balance_signal = "supporting"
    elif evidence_balance_score <= -0.55:
        balance_signal = "strongly_challenging"
    elif evidence_balance_score <= -0.15:
        balance_signal = "challenging"
    else:
        balance_signal = "mixed"

    if balance_signal in {"strongly_supporting", "strongly_challenging"}:
        balance_strength = "strong"
    elif balance_signal == "insufficient":
        balance_strength = "weak"
    else:
        balance_strength = "moderate"

    evidence_balance = {
        "supporting_count": support_count,
        "challenging_count": challenge_count,
        "neutral_count": neutral_count,
        "insufficient_count": insufficient_count,
        "independent_support_count": independent_support_count,
        "independent_challenge_count": independent_challenge_count,
        "support_strength": round(support_strength, 4),
        "challenge_strength": round(challenge_strength, 4),
        "evidence_balance_score": evidence_balance_score,
        "balance_signal": balance_signal,
        "balance_strength": balance_strength,
    }

    additional_research_needed = _research_requests(claim, fragment_analyses, evidence_balance)

    analysis_reasons: List[str] = []
    if support_count and challenge_count:
        analysis_reasons.append("Both support and challenge evidence are present.")
    elif support_count:
        analysis_reasons.append("Support evidence is present without meaningful challenge evidence.")
    elif challenge_count:
        analysis_reasons.append("Challenge evidence is present without enough support.")
    else:
        analysis_reasons.append("Evidence is insufficient for a meaningful adversarial assessment.")

    if any(entry.get("concerns") for entry in supporting_evidence):
        analysis_reasons.append("Some supporting evidence has source-dependence concerns.")
    if any(entry.get("challenge_type") == "numerical_disagreement" for entry in challenging_evidence):
        analysis_reasons.append("Numerical disagreement was detected.")
    if any(entry.get("challenge_type") == "ranking_comparison_disagreement" for entry in challenging_evidence):
        analysis_reasons.append("Independent ranking evidence challenges the claim.")

    return {
        "claim_id": claim_id,
        "parent_claim_id": _safe_text(claim.get("parent_claim_id")) or None,
        "claim_type": _safe_text(claim.get("type")) or "general_factual_claim",
        "supporting_evidence": supporting_evidence,
        "challenging_evidence": challenging_evidence,
        "neutral_evidence": neutral_evidence,
        "evidence_balance": evidence_balance,
        "atomic_claims": [
            {
                "claim_fragment_id": analysis["claim_fragment_id"],
                "parent_claim_id": analysis["parent_claim_id"],
                "claim": analysis["claim"],
                "state": analysis["state"],
                "supporting_evidence_ids": analysis["supporting_evidence_ids"],
                "challenging_evidence_ids": analysis["challenging_evidence_ids"],
                "neutral_evidence_ids": analysis["neutral_evidence_ids"],
                "independent_support_count": analysis["independent_support_count"],
                "independent_challenge_count": analysis["independent_challenge_count"],
                "dominant_support_types": analysis["dominant_support_types"],
                "dominant_challenge_types": analysis["dominant_challenge_types"],
                "evidence_gap": analysis["evidence_gap"],
                "evidence_balance_score": analysis["evidence_balance_score"],
                "summary": analysis["summary"],
                "concerns": analysis.get("concerns", []),
            }
            for analysis in fragment_analyses
        ],
        "additional_research_needed": additional_research_needed,
        "analysis_reasons": _unique(analysis_reasons),
        "stats": {
            "fragment_count": len(fragment_analyses),
            "supporting_relations": support_count,
            "challenging_relations": challenge_count,
            "neutral_relations": neutral_count,
            "independent_support_groups": independent_support_count,
            "independent_challenge_groups": independent_challenge_count,
        },
        "phase": "PHASE_8",
    }
