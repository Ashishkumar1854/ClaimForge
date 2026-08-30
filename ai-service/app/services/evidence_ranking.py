from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher
from hashlib import sha1
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlsplit


SOURCE_TYPE_HIERARCHY = [
    "regulatory_filing",
    "government_source",
    "official_company_source",
    "original_research",
    "authoritative_database",
    "reputable_news",
    "industry_publication",
    "blog",
    "social_media",
    "unknown",
]

SOURCE_AUTHORITY_SCORES = {
    "regulatory_filing": 0.98,
    "government_source": 0.96,
    "official_company_source": 0.92,
    "original_research": 0.90,
    "authoritative_database": 0.86,
    "reputable_news": 0.76,
    "industry_publication": 0.66,
    "blog": 0.42,
    "social_media": 0.30,
    "unknown": 0.55,
}

CLAIM_TYPE_WEIGHT_PROFILES = {
    "financial_metric": {
        "authority": 0.28,
        "relevance": 0.18,
        "directness": 0.26,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.06,
        "completeness": 0.05,
    },
    "market_size": {
        "authority": 0.28,
        "relevance": 0.18,
        "directness": 0.26,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.06,
        "completeness": 0.05,
    },
    "growth_rate": {
        "authority": 0.27,
        "relevance": 0.18,
        "directness": 0.26,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.07,
        "completeness": 0.05,
    },
    "percentage": {
        "authority": 0.26,
        "relevance": 0.18,
        "directness": 0.26,
        "primary_source": 0.11,
        "independence": 0.05,
        "freshness": 0.07,
        "completeness": 0.07,
    },
    "user_count": {
        "authority": 0.27,
        "relevance": 0.18,
        "directness": 0.26,
        "primary_source": 0.11,
        "independence": 0.05,
        "freshness": 0.07,
        "completeness": 0.06,
    },
    "forecast": {
        "authority": 0.27,
        "relevance": 0.18,
        "directness": 0.24,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.08,
        "completeness": 0.06,
    },
    "comparison": {
        "authority": 0.22,
        "relevance": 0.24,
        "directness": 0.18,
        "primary_source": 0.08,
        "independence": 0.17,
        "freshness": 0.06,
        "completeness": 0.05,
    },
    "ranking": {
        "authority": 0.22,
        "relevance": 0.24,
        "directness": 0.18,
        "primary_source": 0.08,
        "independence": 0.17,
        "freshness": 0.06,
        "completeness": 0.05,
    },
    "product_fact": {
        "authority": 0.26,
        "relevance": 0.20,
        "directness": 0.26,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.06,
        "completeness": 0.05,
    },
    "company_fact": {
        "authority": 0.26,
        "relevance": 0.20,
        "directness": 0.26,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.06,
        "completeness": 0.05,
    },
    "date_claim": {
        "authority": 0.25,
        "relevance": 0.20,
        "directness": 0.26,
        "primary_source": 0.12,
        "independence": 0.05,
        "freshness": 0.07,
        "completeness": 0.05,
    },
    "research_statistic": {
        "authority": 0.27,
        "relevance": 0.20,
        "directness": 0.23,
        "primary_source": 0.11,
        "independence": 0.05,
        "freshness": 0.07,
        "completeness": 0.07,
    },
    "general_factual_claim": {
        "authority": 0.24,
        "relevance": 0.22,
        "directness": 0.22,
        "primary_source": 0.10,
        "independence": 0.06,
        "freshness": 0.08,
        "completeness": 0.08,
    },
    "ambiguous_claim": {
        "authority": 0.23,
        "relevance": 0.22,
        "directness": 0.20,
        "primary_source": 0.08,
        "independence": 0.07,
        "freshness": 0.10,
        "completeness": 0.10,
    },
}

PRIMARY_SOURCE_BUCKETS = {
    "regulatory_filing",
    "government_source",
    "official_company_source",
    "original_research",
}

SECONDARY_SOURCE_BUCKETS = {
    "authoritative_database",
    "reputable_news",
    "industry_publication",
}

WEAK_SOURCE_BUCKETS = {
    "blog",
    "social_media",
}

GOVERNMENT_DOMAIN_HINTS = (
    ".gov",
    ".gov.",
    "worldbank.org",
    "imf.org",
    "oecd.org",
    "who.int",
    "census.gov",
    "bls.gov",
    "ec.europa.eu",
    "europa.eu",
    "rbi.org.in",
    "sebi.gov.in",
)

REGULATORY_DOMAIN_HINTS = (
    "sec.gov",
    "edgar",
    "fca.org.uk",
    "fsa.go.jp",
    "asic.gov.au",
    "esma.europa.eu",
)

OFFICIAL_COMPANY_DOMAIN_HINTS = (
    "investor",
    "ir.",
    "investors.",
    "newsroom",
    "press",
    "about.",
    "docs.",
    "help.",
    "support.",
    "blog.",
)

ORIGINAL_RESEARCH_DOMAIN_HINTS = (
    "arxiv.org",
    "nature.com",
    "science.org",
    "pubmed",
    "ssrn.com",
    "nber.org",
    "doi.org",
    "springer.com",
    "wiley.com",
    "acm.org",
    "ieee.org",
)

REPUTABLE_NEWS_DOMAIN_HINTS = (
    "reuters.com",
    "apnews.com",
    "bloomberg.com",
    "ft.com",
    "wsj.com",
    "cnbc.com",
    "bbc.com",
    "nytimes.com",
    "economictimes.indiatimes.com",
    "thehindu.com",
    "nikkei.com",
)

INDUSTRY_PUBLICATION_DOMAIN_HINTS = (
    "techcrunch.com",
    "theverge.com",
    "zdnet.com",
    "venturebeat.com",
    "searchenginejournal.com",
    "protocol.com",
    "crunchbase.com",
)

BLOG_DOMAIN_HINTS = (
    "medium.com",
    "substack.com",
    "blogspot.com",
    "wordpress.com",
    "hashnode.dev",
    "ghost.io",
)

SOCIAL_DOMAIN_HINTS = (
    "x.com",
    "twitter.com",
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "reddit.com",
    "tiktok.com",
)

CURRENTNESS_WORDS = {
    "current",
    "currently",
    "latest",
    "recent",
    "now",
    "today",
    "present",
    "ongoing",
}

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "have",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "were",
    "will",
    "with",
    "within",
    "without",
    "about",
    "into",
    "during",
    "than",
    "over",
    "company",
    "report",
    "reports",
    "reported",
    "article",
    "news",
    "source",
    "page",
    "website",
}


@dataclass
class RankedEvidence:
    evidence_id: str
    rank: int
    evidence_group_id: str
    source_classification: str
    source_type_bucket: str
    publication_metadata: str
    authority_score: float
    relevance_score: float
    directness_score: float
    primary_source: Optional[bool]
    independence: str
    freshness_signal: str
    completeness: str
    overall_score: float
    ranking_reasons: List[str] = field(default_factory=list)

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
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [token for token in tokens if token not in STOPWORDS and len(token) > 1]


def _unique(values: Iterable[str]) -> List[str]:
    seen: List[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen


def _extract_domain(url: str) -> str:
    if not url:
        return ""
    parsed = urlsplit(url)
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def _similarity(left: str, right: str) -> float:
    left_norm = _normalize_key(left)
    right_norm = _normalize_key(right)
    if not left_norm or not right_norm:
        return 0.0
    return SequenceMatcher(None, left_norm, right_norm).ratio()


def _published_datetime(value: Any) -> Optional[datetime]:
    text = _safe_text(value)
    if not text:
        return None

    normalized = text.replace("Z", "+00:00")
    candidates = (
        normalized,
        normalized.replace(" ", "T"),
    )
    for candidate in candidates:
        try:
            parsed = datetime.fromisoformat(candidate)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue

    year_match = re.fullmatch(r"(19|20)\d{2}", text)
    if year_match:
        return datetime(int(text), 1, 1, tzinfo=timezone.utc)

    return None


def _publication_metadata_state(record: Dict[str, Any]) -> str:
    has_title = bool(_safe_text(record.get("title")))
    has_source = bool(_safe_text(record.get("source_name")))
    has_url = bool(_safe_text(record.get("url") or record.get("final_url")))
    has_date = bool(_published_datetime(record.get("published_at")))

    if has_title and has_source and has_url and has_date:
        return "present"
    if has_title or has_source or has_date:
        return "partial"
    return "missing"


def _classify_source(record: Dict[str, Any]) -> Tuple[str, str, List[str]]:
    url = _safe_text(record.get("final_url") or record.get("url"))
    domain = _extract_domain(url)
    source_name = _safe_text(record.get("source_name") or record.get("title"))
    source_type_hint = _safe_text(record.get("source_type")).lower()

    reasons: List[str] = []

    def matches(any_hints: Iterable[str]) -> bool:
        haystack = " ".join([domain, source_name, source_type_hint]).lower()
        return any(hint in haystack for hint in any_hints)

    if matches(REGULATORY_DOMAIN_HINTS) or source_type_hint in {"official_filing", "regulatory_filing"}:
        return "regulatory_filing", "regulatory_filing", ["Regulatory filing or filing host"]

    if matches(GOVERNMENT_DOMAIN_HINTS) or source_type_hint in {"government_dataset", "official_dataset"}:
        return "government_source", "government_source", ["Government or statistical source"]

    if matches(ORIGINAL_RESEARCH_DOMAIN_HINTS) or source_type_hint in {"primary_research", "original_research", "academic_publication"}:
        return "original_research", "original_research", ["Original research or academic source"]

    if matches(OFFICIAL_COMPANY_DOMAIN_HINTS) or source_type_hint in {
        "official_company_source",
        "official_documentation",
        "official_announcement",
        "official_investor_relations",
        "official_report",
    }:
        return "official_company_source", "official_company_source", ["Official company or documentation source"]

    if matches(REPUTABLE_NEWS_DOMAIN_HINTS) or source_type_hint in {"reputable_news", "news_article"}:
        return "reputable_news", "reputable_news", ["Reputable news source"]

    if matches(INDUSTRY_PUBLICATION_DOMAIN_HINTS) or source_type_hint in {"industry_publication", "analyst_article"}:
        return "industry_publication", "industry_publication", ["Industry publication"]

    if matches(BLOG_DOMAIN_HINTS) or source_type_hint in {"blog", "anonymous_page"}:
        return "blog", "blog", ["Blog or low-trust publication"]

    if matches(SOCIAL_DOMAIN_HINTS) or source_type_hint in {"social_media"}:
        return "social_media", "social_media", ["Social or user-generated source"]

    if source_type_hint in SOURCE_TYPE_HIERARCHY:
        return source_type_hint, source_type_hint, ["Source type inherited from existing evidence metadata"]

    if domain:
        reasons.append("Unknown source type with publishable metadata")
    else:
        reasons.append("Source type and domain are unknown")
    return "unknown", "unknown", reasons


def _authority_score(source_bucket: str, record: Dict[str, Any], classification_reasons: List[str]) -> float:
    score = SOURCE_AUTHORITY_SCORES.get(source_bucket, SOURCE_AUTHORITY_SCORES["unknown"])

    url = _safe_text(record.get("final_url") or record.get("url"))
    domain = _extract_domain(url)
    title = _safe_text(record.get("title"))
    source_name = _safe_text(record.get("source_name"))
    content_status = _safe_text(record.get("content_status"))

    if domain and any(hint in domain for hint in REGULATORY_DOMAIN_HINTS):
        score = min(1.0, score + 0.03)
        classification_reasons.append("Regulatory domain signal")
    if domain and any(hint in domain for hint in GOVERNMENT_DOMAIN_HINTS):
        score = min(1.0, score + 0.03)
        classification_reasons.append("Government domain signal")
    if domain and any(hint in domain for hint in OFFICIAL_COMPANY_DOMAIN_HINTS):
        score = min(1.0, score + 0.02)
        classification_reasons.append("Official company domain signal")
    if title and re.search(r"\b(annual report|10-k|10-k|form 10-k|earnings release|press release|documentation|reference)\b", title, re.I):
        score = min(1.0, score + 0.02)
        classification_reasons.append("Publication title suggests primary documentation")
    if source_name and source_name == title and source_bucket in PRIMARY_SOURCE_BUCKETS:
        score = min(1.0, score + 0.01)
    if content_status == "search_result_only" and source_bucket in WEAK_SOURCE_BUCKETS:
        score = max(0.0, score - 0.05)

    return round(score, 4)


def _claim_focus_terms(claim: Dict[str, Any]) -> Dict[str, List[str]]:
    claim_text = _safe_text(claim.get("claim") or claim.get("text"))
    context = claim.get("context") if isinstance(claim.get("context"), dict) else {}
    entities = [item for item in (claim.get("entities") or []) if isinstance(item, dict)]
    numbers = [item for item in (claim.get("numbers") or []) if isinstance(item, dict)]
    dates = [item for item in (claim.get("dates") or []) if isinstance(item, dict)]
    geography = [item for item in (claim.get("geography") or []) if isinstance(item, str)]

    weighted_terms: List[Tuple[str, float]] = []

    for token in _tokenize(claim_text):
        weighted_terms.append((token, 1.0))

    for entity in entities:
        name = _safe_text(entity.get("name"))
        if name:
            weighted_terms.append((_normalize_key(name), 2.0))

    for item in numbers:
        raw_text = _safe_text(item.get("raw_text") or item.get("value"))
        metric = _safe_text(item.get("metric"))
        if raw_text:
            weighted_terms.append((_normalize_key(raw_text), 2.5))
        if metric:
            weighted_terms.append((_normalize_key(metric), 1.5))

    for item in dates:
        raw_text = _safe_text(item.get("raw_text") or item.get("value"))
        if raw_text:
            weighted_terms.append((_normalize_key(raw_text), 2.2))

    for item in geography:
        weighted_terms.append((_normalize_key(item), 1.4))

    for value in (context.get("metric"), context.get("industry"), context.get("comparison_group")):
        text = _safe_text(value)
        if text:
            weighted_terms.append((_normalize_key(text), 1.3))

    filtered = [(term, weight) for term, weight in weighted_terms if term]
    return {
        "claim_text": [claim_text],
        "terms": [term for term, _ in filtered],
        "weighted_terms": filtered,
        "numbers": [_normalize_key(_safe_text(item.get("raw_text") or item.get("value"))) for item in numbers if _safe_text(item.get("raw_text") or item.get("value"))],
        "dates": [_normalize_key(_safe_text(item.get("raw_text") or item.get("value"))) for item in dates if _safe_text(item.get("raw_text") or item.get("value"))],
        "entities": [_normalize_key(_safe_text(item.get("name"))) for item in entities if _safe_text(item.get("name"))],
        "geography": [_normalize_key(item) for item in geography if item],
    }


def _evidence_text(record: Dict[str, Any]) -> str:
    parts = [
        _safe_text(record.get("title")),
        _safe_text(record.get("source_name")),
        _safe_text(record.get("query")),
        _safe_text(record.get("relevant_text")),
        _safe_text(record.get("snippet")),
        _safe_text(record.get("notes")),
    ]
    return _normalize_whitespace(" ".join(part for part in parts if part))


def _match_weighted_terms(weighted_terms: List[Tuple[str, float]], evidence_text: str) -> Tuple[float, float]:
    evidence_norm = _normalize_key(evidence_text)
    tokens = set(_tokenize(evidence_text))
    matched_weight = 0.0
    total_weight = 0.0

    for term, weight in weighted_terms:
        total_weight += weight
        if not term:
            continue
        if term in evidence_norm or term in tokens:
            matched_weight += weight
            continue

        term_tokens = term.split()
        if term_tokens and all(token in tokens for token in term_tokens):
            matched_weight += weight * 0.9

    return matched_weight, total_weight


def _relevance_score(claim: Dict[str, Any], record: Dict[str, Any], claim_terms: Dict[str, List[str]]) -> float:
    evidence_text = _evidence_text(record)
    if not evidence_text:
        return 0.0

    matched_weight, total_weight = _match_weighted_terms(claim_terms["weighted_terms"], evidence_text)
    if total_weight <= 0:
        base = 0.05 if evidence_text else 0.0
        return round(base, 4)

    overlap = matched_weight / total_weight

    title = _safe_text(record.get("title"))
    snippet = _safe_text(record.get("snippet"))
    relevant_text = _safe_text(record.get("relevant_text"))
    search_context = _safe_text(record.get("query"))
    title_bonus = 0.0
    if title and any(token in _tokenize(title) for token in claim_terms["terms"][:4]):
        title_bonus += 0.08
    if search_context and any(token in _tokenize(search_context) for token in claim_terms["terms"][:4]):
        title_bonus += 0.04
    if snippet and relevant_text and _similarity(snippet, relevant_text) > 0.8:
        title_bonus += 0.03

    if claim.get("type") in {"comparison", "ranking"} and len(claim_terms["entities"]) >= 2:
        entity_tokens = sum(1 for entity in claim_terms["entities"] if entity in _tokenize(evidence_text))
        if entity_tokens >= 2:
            title_bonus += 0.08

    score = min(1.0, (overlap * 0.88) + title_bonus)
    if _safe_text(record.get("content_status")) == "search_result_only":
        score = min(score, 0.78 if score > 0.78 else score)

    return round(score, 4)


def _critical_match_ratio(claim_terms: Dict[str, List[str]], evidence_text: str) -> float:
    critical_terms = _unique(claim_terms["entities"] + claim_terms["numbers"] + claim_terms["dates"] + claim_terms["geography"])
    if not critical_terms:
        return 0.0

    evidence_norm = _normalize_key(evidence_text)
    matches = 0
    for term in critical_terms:
        if term and (term in evidence_norm or term in _tokenize(evidence_text)):
            matches += 1
    return matches / len(critical_terms)


def _directness(claim: Dict[str, Any], record: Dict[str, Any], claim_terms: Dict[str, List[str]]) -> Tuple[str, float, List[str]]:
    evidence_text = _evidence_text(record)
    evidence_tokens = set(_tokenize(evidence_text))
    reasons: List[str] = []

    content_status = _safe_text(record.get("content_status"))
    claim_text = _safe_text(claim.get("claim") or claim.get("text"))
    claim_text_norm = _normalize_key(claim_text)

    if claim_text_norm and claim_text_norm in _normalize_key(evidence_text):
        reasons.append("Evidence text closely matches the claim")

    if _safe_text(record.get("snippet")) and _safe_text(record.get("relevant_text")):
        if _similarity(_safe_text(record.get("snippet")), _safe_text(record.get("relevant_text"))) > 0.75:
            reasons.append("Search snippet and fetched text align")

    critical_ratio = _critical_match_ratio(claim_terms, evidence_text)
    if critical_ratio >= 0.75 or "Evidence text closely matches the claim" in reasons:
        label = "direct"
        score = 0.84 + (critical_ratio * 0.12)
    elif critical_ratio >= 0.35:
        label = "indirect"
        score = 0.54 + (critical_ratio * 0.18)
    else:
        label = "contextual"
        score = 0.26 + (critical_ratio * 0.12)

    if content_status == "fetched" and _safe_text(record.get("relevant_text")):
        score += 0.08
        reasons.append("Fetched source text is available")
    elif content_status == "search_result_only":
        score = min(score, 0.74)
        reasons.append("Only search-result content is available")

    numeric_claim = claim.get("type") in {"financial_metric", "market_size", "growth_rate", "percentage", "user_count"}
    if numeric_claim and claim_terms["numbers"]:
        if all(term in _normalize_key(evidence_text) for term in claim_terms["numbers"] if term):
            score += 0.10
            reasons.append("Exact numeric evidence found")

    if claim_terms["dates"]:
        if any(term and term in _normalize_key(evidence_text) for term in claim_terms["dates"]):
            score += 0.06
            reasons.append("Relevant date or period is present")

    if claim_terms["entities"]:
        if any(term and term in _normalize_key(evidence_text) for term in claim_terms["entities"]):
            score += 0.04
            reasons.append("Claim entity is mentioned")

    if content_status == "search_result_only" and not evidence_tokens:
        score = min(score, 0.35)
        if "Only search-result content is available" not in reasons:
            reasons.append("Only search-result metadata is available")

    score = max(0.0, min(1.0, score))
    return label, round(score, 4), reasons


def _freshness_signal(claim: Dict[str, Any], record: Dict[str, Any], as_of: Optional[datetime] = None) -> Tuple[str, float, List[str]]:
    as_of = as_of or datetime.now(timezone.utc)
    published_at = _published_datetime(record.get("published_at"))
    claim_text = _safe_text(claim.get("claim") or claim.get("text")).lower()
    requires_currentness = any(word in claim_text for word in CURRENTNESS_WORDS) or claim.get("type") in {
        "forecast",
        "user_count",
        "market_size",
        "financial_metric",
        "growth_rate",
    }

    reasons: List[str] = []
    if not published_at:
        return "unknown", 0.5 if not requires_currentness else 0.42, ["No publication date available"]

    age_days = max(0, (as_of - published_at).days)
    if age_days <= 730:
        signal = "recent"
        score = 1.0 if requires_currentness else 0.82
        reasons.append("Publication date is recent")
    else:
        signal = "historical"
        score = 0.78 if not requires_currentness else 0.60
        reasons.append("Publication date is historical")

    if re.search(r"\b(20\d{2}|19\d{2})\b", claim_text):
        claim_years = [int(value) for value in re.findall(r"\b(20\d{2}|19\d{2})\b", claim_text)]
        if claim_years and published_at.year in claim_years:
            score = min(1.0, score + 0.08)
            reasons.append("Publication year aligns with the claim timeframe")

    return signal, round(score, 4), reasons


def _completeness_score(record: Dict[str, Any], claim_terms: Dict[str, List[str]]) -> Tuple[str, float, List[str]]:
    content_status = _safe_text(record.get("content_status"))
    relevant_text = _safe_text(record.get("relevant_text"))
    snippet = _safe_text(record.get("snippet"))
    title = _safe_text(record.get("title"))

    evidence_text = _evidence_text(record)
    reasons: List[str] = []

    if content_status == "fetched" and len(relevant_text) >= 60:
        score = 1.0
        label = "complete"
        reasons.append("Fetched full page text is available")
    elif content_status == "fetched" and len(relevant_text) >= 25:
        score = 0.84
        label = "complete"
        reasons.append("Fetched source text provides substantial detail")
    elif content_status == "search_result_only" and len(snippet) >= 80:
        score = 0.56
        label = "partial"
        reasons.append("Only search snippet is available")
    elif title and (claim_terms["terms"] and any(term in _normalize_key(evidence_text) for term in claim_terms["terms"][:3])):
        score = 0.66
        label = "partial"
        reasons.append("Title and snippet are related, but full text is missing")
    else:
        score = 0.42
        label = "partial"
        reasons.append("Evidence is fragmentary")

    if any(term in _normalize_key(evidence_text) for term in claim_terms["numbers"]):
        score = min(1.0, score + 0.06)
        reasons.append("Numeric detail is present")
    if any(term in _normalize_key(evidence_text) for term in claim_terms["dates"]):
        score = min(1.0, score + 0.04)
        reasons.append("Date detail is present")

    return label, round(score, 4), reasons


def _primary_source_signal(source_bucket: str, record: Dict[str, Any], classification_reasons: List[str]) -> Tuple[Optional[bool], float, List[str]]:
    source_type_hint = _safe_text(record.get("source_type")).lower()
    domain = _extract_domain(_safe_text(record.get("final_url") or record.get("url")))
    reasons: List[str] = list(classification_reasons)

    if source_bucket in PRIMARY_SOURCE_BUCKETS:
        score = 1.0
        reasons.append("Primary source bucket")
        return True, score, reasons

    if source_bucket in SECONDARY_SOURCE_BUCKETS:
        score = 0.35
        reasons.append("Secondary source bucket")
        return False, score, reasons

    if source_bucket in WEAK_SOURCE_BUCKETS:
        score = 0.15
        reasons.append("Weak source bucket")
        return False, score, reasons

    if source_type_hint in {"official_source", "primary_source"} or any(hint in domain for hint in REGULATORY_DOMAIN_HINTS):
        score = 0.9
        reasons.append("Primary-source-like metadata")
        return True, score, reasons

    return None, 0.5, ["Primary source status unknown"]


def _independence_label(record: Dict[str, Any], group: Dict[str, Any]) -> Tuple[str, float, List[str]]:
    reasons: List[str] = []
    if group["member_count"] > 1:
        if group["group_type"] == "same_source":
            reasons.append("Same source or canonical URL appears multiple times")
            return "same_source", 0.35, reasons
        if group["group_type"] == "syndicated":
            reasons.append("Syndicated content appears across multiple publishers")
            return "syndicated", 0.20, reasons
    reasons.append("No shared-origin signal detected")
    return "independent", 1.0, reasons


def _canonical_signature(record: Dict[str, Any]) -> str:
    canonical_url = _safe_text(record.get("final_url") or record.get("url"))
    title = _safe_text(record.get("title"))
    snippet = _safe_text(record.get("snippet") or record.get("relevant_text"))
    signature = f"{_normalize_key(canonical_url)}|{_normalize_key(title)}|{_normalize_key(snippet)[:160]}"
    return sha1(signature.encode("utf-8")).hexdigest()[:12]


def _group_records(evidence_records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    groups: List[Dict[str, Any]] = []

    for record in evidence_records:
        url = _safe_text(record.get("final_url") or record.get("url"))
        domain = _extract_domain(url)
        title = _safe_text(record.get("title"))
        snippet = _safe_text(record.get("snippet") or record.get("relevant_text"))
        canonical_url = _normalize_key(url)
        signature = _canonical_signature(record)

        same_source_match: Optional[Dict[str, Any]] = None
        same_source_reason = "Unique source"
        syndicated_match: Optional[Dict[str, Any]] = None
        syndicated_reason = "Unique source"
        syndicated_anchor_reason: Optional[str] = None

        for group in groups:
            representative = group["members"][0]
            rep_url = _safe_text(representative.get("final_url") or representative.get("url"))
            rep_domain = _extract_domain(rep_url)
            rep_title = _safe_text(representative.get("title"))
            rep_snippet = _safe_text(representative.get("snippet") or representative.get("relevant_text"))
            rep_signature = representative.get("_ranking_signature")

            if canonical_url and canonical_url == _normalize_key(rep_url):
                same_source_match = group
                same_source_reason = "Same canonical URL"
                break

            title_similarity = _similarity(title, rep_title)
            snippet_similarity = _similarity(snippet, rep_snippet)
            content_similarity = _similarity(_evidence_text(record), _evidence_text(representative))

            if domain and rep_domain and domain == rep_domain and (title_similarity >= 0.72 or content_similarity >= 0.72):
                same_source_match = group
                same_source_reason = "Same publisher and highly similar content"
                break

        if same_source_match is None:
            for group in groups:
                representative = group["members"][0]
                rep_title = _safe_text(representative.get("title"))
                rep_snippet = _safe_text(representative.get("snippet") or representative.get("relevant_text"))
                rep_signature = representative.get("_ranking_signature")
                title_similarity = _similarity(title, rep_title)
                snippet_similarity = _similarity(snippet, rep_snippet)
                content_similarity = _similarity(_evidence_text(record), _evidence_text(representative))

                if group.get("group_type") == "same_source" and title_similarity >= 0.90 and (snippet_similarity >= 0.72 or content_similarity >= 0.78):
                    syndicated_anchor_reason = "Highly similar title/snippet to a same-source cluster"
                    break

                if title_similarity >= 0.90 and (snippet_similarity >= 0.72 or content_similarity >= 0.78):
                    syndicated_match = group
                    syndicated_reason = "Highly similar title/snippet across publishers"
                    break

                if rep_signature == signature and title_similarity >= 0.82:
                    syndicated_match = group
                    syndicated_reason = "Matching content signature across sources"
                    break

        matched_type = "independent"
        if same_source_match is not None:
            matched_group = same_source_match
            matched_type = "same_source"
            matched_reason = same_source_reason
        elif syndicated_match is not None:
            matched_group = syndicated_match
            matched_type = "syndicated"
            matched_reason = syndicated_reason
        elif syndicated_anchor_reason is not None:
            matched_group = {
                "evidence_group_id": f"group_{len(groups) + 1:03d}",
                "members": [],
                "group_type": "syndicated",
                "reason": syndicated_anchor_reason,
            }
            groups.append(matched_group)
            matched_type = "syndicated"
            matched_reason = syndicated_anchor_reason
        else:
            matched_group = {
                "evidence_group_id": f"group_{len(groups) + 1:03d}",
                "members": [],
                "group_type": "independent",
                "reason": "Unique source",
            }
            groups.append(matched_group)

        if matched_type != "independent":
            matched_group["group_type"] = matched_type
            matched_group["reason"] = matched_reason

        record["_ranking_signature"] = signature
        matched_group["members"].append(record)

    for group in groups:
        group["member_evidence_ids"] = [member.get("evidence_id") for member in group["members"] if member.get("evidence_id")]
        group["member_count"] = len(group["members"])
        group["domains"] = _unique([_extract_domain(_safe_text(member.get("final_url") or member.get("url"))) for member in group["members"] if _safe_text(member.get("final_url") or member.get("url"))])
        if group["member_count"] == 1:
            group["group_type"] = "independent"
            group["reason"] = "Unique source"

    same_source_groups = [group for group in groups if group["group_type"] == "same_source"]
    for group in groups:
        if group["group_type"] != "independent" or group["member_count"] != 1:
            continue
        representative = group["members"][0]
        rep_title = _safe_text(representative.get("title"))
        rep_snippet = _safe_text(representative.get("snippet") or representative.get("relevant_text"))
        rep_text = _evidence_text(representative)

        for source_group in same_source_groups:
            source_rep = source_group["members"][0]
            source_title = _safe_text(source_rep.get("title"))
            source_snippet = _safe_text(source_rep.get("snippet") or source_rep.get("relevant_text"))
            source_text = _evidence_text(source_rep)
            if _similarity(rep_title, source_title) >= 0.90 and (
                _similarity(rep_snippet, source_snippet) >= 0.72 or _similarity(rep_text, source_text) >= 0.78
            ):
                group["group_type"] = "syndicated"
                group["reason"] = "Highly similar title/snippet to a same-source cluster"
                break

    return groups


def _claim_type_weights(claim_type: str) -> Dict[str, float]:
    profile = CLAIM_TYPE_WEIGHT_PROFILES.get(claim_type, CLAIM_TYPE_WEIGHT_PROFILES["general_factual_claim"])
    total = sum(profile.values())
    if not total:
        return profile
    return {key: value / total for key, value in profile.items()}


def rank_evidence_for_claim(
    claim: Dict[str, Any],
    evidence_records: List[Dict[str, Any]],
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    claim_id = _safe_text(claim.get("claim_id")) or "claim_unknown"
    claim_type = _safe_text(claim.get("type")) or "general_factual_claim"
    weights = _claim_type_weights(claim_type)
    claim_terms = _claim_focus_terms(claim)
    as_of = as_of or datetime.now(timezone.utc)

    records = [dict(record) for record in evidence_records if isinstance(record, dict)]
    grouped_records = _group_records(records) if records else []

    group_lookup: Dict[str, Dict[str, Any]] = {}
    for group in grouped_records:
        for member in group["members"]:
            evidence_id = _safe_text(member.get("evidence_id"))
            if evidence_id:
                group_lookup[evidence_id] = group

    ranked_entries: List[Dict[str, Any]] = []

    for original_index, record in enumerate(records):
        evidence_id = _safe_text(record.get("evidence_id")) or f"evidence_{original_index + 1:04d}"
        group = group_lookup.get(evidence_id)
        if group is None:
            group = {
                "evidence_group_id": f"group_{original_index + 1:03d}",
                "members": [record],
                "group_type": "independent",
                "reason": "Unique source",
                "member_count": 1,
            }

        source_bucket, source_classification, classification_reasons = _classify_source(record)
        authority_score = _authority_score(source_bucket, record, classification_reasons)
        relevance_score = _relevance_score(claim, record, claim_terms)
        directness_label, directness_score, directness_reasons = _directness(claim, record, claim_terms)
        primary_source, primary_score, primary_reasons = _primary_source_signal(source_bucket, record, classification_reasons)
        independence_label, independence_score, independence_reasons = _independence_label(record, group)
        freshness_label, freshness_score, freshness_reasons = _freshness_signal(claim, record, as_of=as_of)
        completeness_label, completeness_score, completeness_reasons = _completeness_score(record, claim_terms)
        comparative_reasons: List[str] = []

        if claim_type in {"comparison", "ranking"}:
            if source_bucket == "official_company_source":
                authority_score = max(0.0, authority_score - 0.12)
                primary_score = min(primary_score, 0.65)
                relevance_score = max(0.0, relevance_score - 0.20)
                comparative_reasons.append("Official company source is less independent for comparative claims")
            elif source_bucket in {"government_source", "original_research", "authoritative_database", "reputable_news"}:
                authority_score = min(1.0, authority_score + 0.04)
                relevance_score = min(1.0, relevance_score + 0.10)
                comparative_reasons.append("Independent comparative source")

        metadata_state = _publication_metadata_state(record)
        metadata_bonus = 0.0
        if metadata_state == "present":
            metadata_bonus = 0.03
        elif metadata_state == "partial":
            metadata_bonus = 0.015

        overall_score = (
            authority_score * weights["authority"]
            + relevance_score * weights["relevance"]
            + directness_score * weights["directness"]
            + primary_score * weights["primary_source"]
            + independence_score * weights["independence"]
            + freshness_score * weights["freshness"]
            + completeness_score * weights["completeness"]
            + metadata_bonus
        )
        overall_score = max(0.0, min(1.0, overall_score))

        ranking_reasons: List[str] = []
        ranking_reasons.extend(primary_reasons)
        ranking_reasons.extend(directness_reasons)
        ranking_reasons.extend(freshness_reasons)
        ranking_reasons.extend(completeness_reasons)
        ranking_reasons.extend(independence_reasons)
        ranking_reasons.extend(comparative_reasons)
        if metadata_state == "present":
            ranking_reasons.append("Publication metadata is present")
        elif metadata_state == "partial":
            ranking_reasons.append("Publication metadata is partial")
        else:
            ranking_reasons.append("Publication metadata is missing")
        if not ranking_reasons:
            ranking_reasons.append("Scored using deterministic source heuristics")

        # -------------------------------------------------------------------
        # Annotate the original record in-place so the top-level
        # claim.evidence array already carries primary-source metadata.
        # This is the fix for "0 Primary Sources" in the frontend.
        # -------------------------------------------------------------------
        source_tier = (
            1 if source_bucket in PRIMARY_SOURCE_BUCKETS else
            2 if source_bucket in SECONDARY_SOURCE_BUCKETS else
            3
        )
        record["primary_source"] = bool(primary_source)
        record["source_type_bucket"] = source_bucket
        record["source_tier"] = source_tier

        ranked_entries.append(
            {
                **{key: value for key, value in record.items() if key != "_ranking_signature"},
                "evidence_group_id": group["evidence_group_id"],
                "source_classification": source_classification,
                "source_type_bucket": source_bucket,
                "publication_metadata": metadata_state,
                "authority_score": round(authority_score, 4),
                "relevance_score": round(relevance_score, 4),
                "directness_score": round(directness_score, 4),
                "directness_label": directness_label,
                "primary_source": primary_source,
                "primary_source_score": round(primary_score, 4),
                "independence": independence_label,
                "independence_score": round(independence_score, 4),
                "freshness_signal": freshness_label,
                "freshness_score": round(freshness_score, 4),
                "completeness": completeness_label,
                "completeness_score": round(completeness_score, 4),
                "overall_score": round(overall_score, 4),
                "ranking_reasons": _unique(ranking_reasons),
                "source_tier": source_tier,
                "_original_index": original_index,
            }
        )


    ranked_entries.sort(
        key=lambda item: (
            -item["overall_score"],
            -item["authority_score"],
            -item["directness_score"],
            -item["relevance_score"],
            item["_original_index"],
        )
    )

    for index, item in enumerate(ranked_entries, start=1):
        item["rank"] = index
        item.pop("_original_index", None)

    # ------------------------------------------------------------------
    # Propagate annotations back onto the ORIGINAL evidence_records dicts
    # (the internal `records` list contains copies; callers pass originals).
    # This ensures claim.evidence items carry primary_source/source_tier.
    # ------------------------------------------------------------------
    annotation_by_id: Dict[str, Dict[str, Any]] = {
        r["evidence_id"]: r
        for r in ranked_entries
        if r.get("evidence_id")
    }
    for orig_record in evidence_records:
        if not isinstance(orig_record, dict):
            continue
        ev_id = _safe_text(orig_record.get("evidence_id"))
        if ev_id and ev_id in annotation_by_id:
            ann = annotation_by_id[ev_id]
            orig_record["primary_source"] = ann.get("primary_source")
            orig_record["source_type_bucket"] = ann.get("source_type_bucket")
            orig_record["source_tier"] = ann.get("source_tier")

    evidence_groups: List[Dict[str, Any]] = []
    for group in grouped_records:
        evidence_groups.append(
            {
                "evidence_group_id": group["evidence_group_id"],
                "group_type": group["group_type"],
                "member_count": group["member_count"],
                "member_evidence_ids": group["member_evidence_ids"],
                "domains": group["domains"],
                "reason": group["reason"],
            }
        )

    return {
        "claim_id": claim_id,
        "claim_type": claim_type,
        "evidence_rankings": ranked_entries,
        "evidence_groups": evidence_groups,
        "scoring_model": {
            "dimension_weights": weights,
            "source_type_hierarchy": SOURCE_TYPE_HIERARCHY,
            "source_authority_scores": SOURCE_AUTHORITY_SCORES,
        },
        "stats": {
            "evidence_count": len(ranked_entries),
            "group_count": len(evidence_groups),
            "independent_groups": sum(1 for group in evidence_groups if group["group_type"] == "independent"),
            "same_source_groups": sum(1 for group in evidence_groups if group["group_type"] == "same_source"),
            "syndicated_groups": sum(1 for group in evidence_groups if group["group_type"] == "syndicated"),
            "ranked_at": as_of.isoformat(),
        },
    }
