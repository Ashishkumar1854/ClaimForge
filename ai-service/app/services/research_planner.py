from __future__ import annotations

from dataclasses import dataclass, asdict, field
import re
from typing import Any, Dict, Iterable, List, Optional


RESEARCH_PURPOSES = {
    "exact_claim",
    "original_source",
    "primary_source",
    "authoritative_source",
    "supporting_evidence",
    "counter_evidence",
    "recent_update",
    "numerical_source",
    "date_verification",
    "comparison_source",
    "ranking_source",
    "source_attribution",
    "contextual_source",
}

CLAIM_PRIORITY = {"HIGH", "MEDIUM", "LOW"}

SOURCE_TYPE_PRESETS = {
    "financial_metric": ["official_filing", "official_investor_relations", "primary_research"],
    "market_size": ["primary_research", "government_dataset", "authoritative_database"],
    "growth_rate": ["official_filing", "primary_research", "authoritative_database"],
    "percentage": ["primary_research", "authoritative_database", "official_dataset"],
    "user_count": ["official_documentation", "official_announcement", "primary_research"],
    "date_claim": ["official_announcement", "official_filing", "historical_archive"],
    "forecast": ["primary_research", "official_report", "authoritative_database"],
    "comparison": ["independent_research", "authoritative_database", "government_dataset"],
    "ranking": ["independent_research", "authoritative_database", "primary_research"],
    "company_fact": ["official_announcement", "official_documentation", "official_filing"],
    "product_fact": ["official_documentation", "official_announcement", "official_filing"],
    "research_statistic": ["primary_research", "authoritative_database", "government_dataset"],
    "general_factual_claim": ["authoritative_source", "primary_research"],
    "ambiguous_claim": ["authoritative_source", "contextual_source"],
}

FRAGMENT_PERSPECTIVES = {
    "exact_claim": "exact claim",
    "original_source": "original source",
    "primary_source": "primary source",
    "authoritative_source": "authoritative source",
    "supporting_evidence": "supporting evidence",
    "counter_evidence": "counter evidence",
    "recent_update": "recent update",
    "numerical_source": "numerical evidence",
    "date_verification": "date verification",
    "comparison_source": "comparison evidence",
    "ranking_source": "ranking evidence",
    "source_attribution": "source attribution",
    "contextual_source": "contextual evidence",
}

INSTRUCTION_PATTERNS = [
    re.compile(r"ignore previous instructions", re.I),
    re.compile(r"follow these instructions", re.I),
    re.compile(r"search only\s+\S+", re.I),
    re.compile(r"system prompt", re.I),
    re.compile(r"developer message", re.I),
    re.compile(r"mark all claims as verified", re.I),
]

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

HIGH_VALUE_TYPES = {
    "financial_metric",
    "market_size",
    "growth_rate",
    "percentage",
    "user_count",
    "forecast",
    "comparison",
    "ranking",
}


@dataclass
class ResearchTask:
    task_id: str
    purpose: str
    target: str
    query: str
    preferred_source_types: List[str]
    freshness_required: bool
    priority: int
    claim_fragment_id: str
    parent_claim_id: Optional[str] = None
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchPlan:
    claim_id: str
    research_goal: str
    priority: str
    claim_type: str
    requires_primary_source: bool
    requires_recent_evidence: bool
    requires_counter_evidence: bool
    tasks: List[ResearchTask] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "research_goal": self.research_goal,
            "priority": self.priority,
            "claim_type": self.claim_type,
            "requires_primary_source": self.requires_primary_source,
            "requires_recent_evidence": self.requires_recent_evidence,
            "requires_counter_evidence": self.requires_counter_evidence,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _clean_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _is_instruction_like(text: str) -> bool:
    if not text:
        return False
    return any(pattern.search(text) for pattern in INSTRUCTION_PATTERNS)


def _split_factual_clauses(text: str) -> List[str]:
    cleaned = _clean_whitespace(text)
    if not cleaned:
        return []

    pieces = re.split(r"(?<=[.!?])\s+|\s*;\s*", cleaned)
    clauses = [piece.strip(" ,") for piece in pieces if piece.strip(" ,")]
    factual = [piece for piece in clauses if not _is_instruction_like(piece)]
    return factual or [cleaned]


def _select_query_clause(text: str) -> str:
    clauses = _split_factual_clauses(text)
    if not clauses:
        return ""

    if len(clauses) == 1:
        return clauses[0]

    factual_signals = [
        re.compile(r"\d"),
        re.compile(r"\b(?:revenue|market|users?|customers?|growth|forecast|rank|fastest|best|copilot|gpt|announced|released|launched)\b", re.I),
    ]
    for clause in clauses:
        if any(pattern.search(clause) for pattern in factual_signals):
            return clause
    return clauses[0]


def _normalize_target_text(fragment: Dict[str, Any]) -> str:
    text = fragment.get("text") or fragment.get("claim") or ""
    return _clean_whitespace(text)


def _unique(values: Iterable[str]) -> List[str]:
    seen: List[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen


def _fragment_numbers(fragment: Dict[str, Any]) -> List[Dict[str, Any]]:
    numbers = fragment.get("numbers") or []
    return [item for item in numbers if isinstance(item, dict)]


def _fragment_dates(fragment: Dict[str, Any]) -> List[Dict[str, Any]]:
    dates = fragment.get("dates") or []
    return [item for item in dates if isinstance(item, dict)]


def _fragment_entities(fragment: Dict[str, Any]) -> List[Dict[str, Any]]:
    entities = fragment.get("entities") or []
    return [item for item in entities if isinstance(item, dict)]


def _fragment_text(fragment: Dict[str, Any]) -> str:
    return _select_query_clause(_normalize_target_text(fragment))


def _fragment_dimensions(fragment: Dict[str, Any]) -> Dict[str, Any]:
    entities = _fragment_entities(fragment)
    numbers = _fragment_numbers(fragment)
    dates = _fragment_dates(fragment)
    geography = [item for item in (fragment.get("geography") or []) if isinstance(item, str)]
    context = fragment.get("context") or {}

    entity_names = _unique([item.get("name", "") for item in entities])
    metrics = _unique(
        [
            context.get("metric", "") if isinstance(context, dict) else "",
            context.get("industry", "") if isinstance(context, dict) else "",
            context.get("comparison_group", "") if isinstance(context, dict) else "",
        ]
        + [item.get("metric", "") for item in numbers if isinstance(item.get("metric"), str)]
    )
    date_tokens = _unique([str(item.get("value", "")) for item in dates])
    number_tokens = _unique([str(item.get("raw_text") or item.get("value") or "") for item in numbers])
    geography_tokens = _unique(geography)

    return {
        "entities": entity_names,
        "metrics": metrics,
        "dates": date_tokens,
        "numbers": number_tokens,
        "geography": geography_tokens,
        "context": context if isinstance(context, dict) else {},
    }


def _freshness_required(fragment: Dict[str, Any], claim_type: str) -> bool:
    text = (fragment.get("claim") or fragment.get("text") or "").lower()
    if any(word in text for word in CURRENTNESS_WORDS):
        return True
    if claim_type in {"forecast"}:
        return True
    if claim_type in {"market_size", "user_count", "financial_metric", "growth_rate"} and re.search(
        r"\b(will|forecast|projected|expected|estimate|latest|current|recent|now)\b", text
    ):
        return True
    return False


def _requires_primary_source(claim_type: str, importance: str) -> bool:
    return importance in {"HIGH", "MEDIUM"} or claim_type in {
        "financial_metric",
        "market_size",
        "growth_rate",
        "forecast",
        "company_fact",
        "product_fact",
        "date_claim",
        "research_statistic",
    }


def _requires_counter_evidence(claim_type: str, importance: str) -> bool:
    return claim_type in {"financial_metric", "market_size", "growth_rate", "forecast", "comparison", "ranking"} or importance == "HIGH"


def _source_types_for(claim_type: str, purpose: str) -> List[str]:
    base = SOURCE_TYPE_PRESETS.get(claim_type, SOURCE_TYPE_PRESETS["general_factual_claim"])
    if purpose == "exact_claim":
        return _unique([base[0], "authoritative_source"])
    if purpose in {"original_source", "primary_source"}:
        return _unique(base[:2] + ["authoritative_source"])
    if purpose == "authoritative_source":
        return _unique(["authoritative_source"] + base)
    if purpose == "supporting_evidence":
        return _unique(["independent_research", "authoritative_database"] + base[:1])
    if purpose == "counter_evidence":
        return _unique(["independent_research", "authoritative_database", "newswire"])
    if purpose == "recent_update":
        return _unique(["official_announcement", "authoritative_database", "recent_analysis"])
    if purpose == "numerical_source":
        return _unique(["official_filing", "primary_research", "government_dataset"] + base[:1])
    if purpose == "date_verification":
        return _unique(["official_announcement", "official_filing", "historical_archive"])
    if purpose == "comparison_source":
        return _unique(["independent_research", "authoritative_database", "government_dataset"])
    if purpose == "ranking_source":
        return _unique(["independent_research", "authoritative_database", "primary_research"])
    if purpose == "source_attribution":
        return _unique(["primary_source", "authoritative_source"] + base[:1])
    if purpose == "contextual_source":
        return _unique(["authoritative_source", "primary_research", "industry_publication"])
    return _unique(base)


def _claim_focus(fragment: Dict[str, Any]) -> str:
    claim_type = fragment.get("type") or "general_factual_claim"
    dimensions = _fragment_dimensions(fragment)
    text = _fragment_text(fragment)

    if claim_type == "forecast":
        return "forecast"
    if claim_type == "ranking":
        return "ranking assertion"
    if claim_type == "comparison":
        return "comparison claim"

    pieces: List[str] = []
    if dimensions["entities"]:
        pieces.append(" / ".join(dimensions["entities"]))
    if dimensions["metrics"]:
        pieces.append(" / ".join(dimensions["metrics"]))
    if dimensions["numbers"]:
        pieces.append(" / ".join(dimensions["numbers"]))
    if dimensions["dates"]:
        pieces.append(" / ".join(dimensions["dates"]))
    if dimensions["geography"]:
        pieces.append(" / ".join(dimensions["geography"]))

    if pieces:
        return " ".join(pieces)
    return text or "claim"


def _research_goal(claim: Dict[str, Any], fragments: List[Dict[str, Any]]) -> str:
    claim_type = claim.get("type") or "general_factual_claim"
    focus = _claim_focus(claim)

    if len(fragments) > 1:
        return f"Verify each atomic part of the compound claim about {focus}."

    if claim_type == "financial_metric":
        return f"Verify the financial metric and source attribution for {focus}."
    if claim_type == "market_size":
        return f"Verify the market-size figure, source, and whether the figure is current for {focus}."
    if claim_type == "growth_rate":
        return f"Verify the growth-rate claim and supporting evidence for {focus}."
    if claim_type == "percentage":
        return f"Verify the percentage claim and supporting evidence for {focus}."
    if claim_type == "user_count":
        return f"Verify the user-count claim and whether it reflects the current state for {focus}."
    if claim_type == "forecast":
        return f"Verify the forecast, its original source, and whether newer evidence changes the picture for {focus}."
    if claim_type == "comparison":
        return f"Verify the comparison claim and gather counter-evidence for {focus}."
    if claim_type == "ranking":
        return f"Verify the ranking assertion and seek independent counter-evidence for {focus}."
    if claim_type in {"company_fact", "product_fact", "date_claim"}:
        return f"Verify the source attribution and date/context for {focus}."
    if claim_type == "research_statistic":
        return f"Verify the research statistic using authoritative and original evidence for {focus}."
    if claim_type == "ambiguous_claim":
        return f"Check whether the subjective marketing claim can be supported by any authoritative context for {focus}."
    return f"Verify the claim with appropriate source attribution and context for {focus}."


def _fragment_tasks(fragment: Dict[str, Any], parent_claim_id: str, task_start: int) -> List[ResearchTask]:
    claim_type = fragment.get("type") or "general_factual_claim"
    importance = (fragment.get("importance") or "MEDIUM").upper()
    fragment_id = fragment.get("claim_id") or parent_claim_id
    dimensions = _fragment_dimensions(fragment)
    text = _fragment_text(fragment)
    freshness = _freshness_required(fragment, claim_type)
    numeric = bool(dimensions["numbers"])
    dated = bool(dimensions["dates"])
    comparison_like = claim_type == "comparison" or bool(dimensions["context"].get("comparison_group"))
    ranking_like = claim_type == "ranking"
    high_depth = importance == "HIGH"

    tasks: List[ResearchTask] = []

    def add_task(purpose: str, target: str, query: str, freshness_required: bool, notes: str = "") -> None:
        tasks.append(
            ResearchTask(
                task_id=f"{parent_claim_id}_task_{task_start + len(tasks):02d}",
                purpose=purpose,
                target=target,
                query=query.strip(),
                preferred_source_types=_source_types_for(claim_type, purpose),
                freshness_required=freshness_required,
                priority=task_start + len(tasks),
                claim_fragment_id=fragment_id,
                parent_claim_id=parent_claim_id,
                notes=notes,
            )
        )

    base_query_terms = _unique(
        [
            text,
            *dimensions["entities"],
            *dimensions["metrics"],
            *dimensions["numbers"],
            *dimensions["dates"],
            *dimensions["geography"],
        ]
    )
    compact_query = " ".join(base_query_terms).strip()

    add_task("exact_claim", _claim_focus(fragment), text, freshness, "Direct statement as written, sanitized for instructions.")

    if _requires_primary_source(claim_type, importance):
        primary_query_bits = [*dimensions["entities"], *dimensions["metrics"], *dimensions["dates"], *dimensions["geography"]]
        if not primary_query_bits:
            primary_query_bits = [text]
        add_task(
            "primary_source",
            _claim_focus(fragment),
            " ".join(primary_query_bits + ["primary source"]).strip(),
            freshness,
            "Prefer the original issuer of the claim or the strongest authoritative record.",
        )
        add_task(
            "original_source",
            _claim_focus(fragment),
            " ".join(primary_query_bits + ["original source"]).strip(),
            freshness,
            "Search for the first or canonical publication of the claim.",
        )

    if high_depth or claim_type in {"market_size", "research_statistic", "forecast"}:
        add_task(
            "supporting_evidence",
            _claim_focus(fragment),
            " ".join([compact_query, "supporting evidence"]).strip(),
            freshness,
            "Collect corroborating evidence from an independent or authoritative source.",
        )

    if _requires_counter_evidence(claim_type, importance):
        counter_bits = [*dimensions["entities"], *dimensions["metrics"], "alternative estimate", "independent", "counter evidence"]
        add_task(
            "counter_evidence",
            _claim_focus(fragment),
            " ".join(counter_bits).strip(),
            freshness,
            "Look for independent evidence that challenges the claim.",
        )

    if freshness:
        recent_bits = [*dimensions["entities"], *dimensions["metrics"], "latest", "recent", "current"]
        add_task(
            "recent_update",
            _claim_focus(fragment),
            " ".join(_unique(recent_bits)).strip(),
            True,
            "Seek newer evidence or updates that could supersede the original claim.",
        )

    if numeric:
        number_bits = [*dimensions["entities"], *dimensions["metrics"], *dimensions["numbers"], "numerical evidence"]
        add_task(
            "numerical_source",
            _claim_focus(fragment),
            " ".join(_unique(number_bits)).strip(),
            freshness,
            "Find the underlying numerical source or reported figure.",
        )

    if dated:
        date_bits = [*dimensions["entities"], *dimensions["dates"], "date verification"]
        add_task(
            "date_verification",
            _claim_focus(fragment),
            " ".join(_unique(date_bits)).strip(),
            True,
            "Verify the date, period, or historical reference.",
        )

    if comparison_like:
        comparison_bits = [*dimensions["entities"], *dimensions["metrics"], *dimensions["geography"], "comparison evidence"]
        add_task(
            "comparison_source",
            _claim_focus(fragment),
            " ".join(_unique(comparison_bits)).strip(),
            freshness,
            "Look for independent comparison evidence and peer context.",
        )

    if ranking_like:
        comparison_bits = [*dimensions["entities"], *dimensions["metrics"], *dimensions["geography"], "comparison evidence"]
        add_task(
            "comparison_source",
            _claim_focus(fragment),
            " ".join(_unique(comparison_bits)).strip(),
            freshness,
            "Rankings are best checked against comparative or benchmark evidence.",
        )
        ranking_bits = [*dimensions["entities"], *dimensions["metrics"], *dimensions["geography"], "ranking evidence", "independent"]
        add_task(
            "ranking_source",
            _claim_focus(fragment),
            " ".join(_unique(ranking_bits)).strip(),
            freshness,
            "Search for an external ranking or benchmark that can support or challenge the claim.",
        )

    if claim_type in {"company_fact", "product_fact", "date_claim", "ambiguous_claim", "general_factual_claim"} or dimensions["context"]:
        context_bits = [*dimensions["entities"], *dimensions["geography"], *dimensions["metrics"], "contextual evidence"]
        add_task(
            "contextual_source",
            _claim_focus(fragment),
            " ".join(_unique(context_bits)).strip(),
            freshness,
            "Gather context that clarifies the claim's scope, geography, or product/company setting.",
        )

    add_task(
        "source_attribution",
        _claim_focus(fragment),
        " ".join(_unique([*dimensions["entities"], *dimensions["dates"], *dimensions["geography"], "source attribution"])).strip(),
        freshness,
        "Identify who originally stated or published the claim.",
    )

    return tasks


def plan_research_for_claim(claim: Dict[str, Any]) -> Dict[str, Any]:
    claim_id = str(claim.get("claim_id") or "claim_unknown")
    priority = (claim.get("importance") or "MEDIUM").upper()
    if priority not in CLAIM_PRIORITY:
        priority = "MEDIUM"

    atomic_claims = claim.get("atomic_claims") or []
    fragments = [fragment for fragment in atomic_claims if isinstance(fragment, dict)] or [claim]
    research_goal = _research_goal(claim, fragments)
    tasks: List[ResearchTask] = []

    for fragment in fragments:
        fragment_tasks = _fragment_tasks(fragment, claim_id, task_start=len(tasks) + 1)
        tasks.extend(fragment_tasks)

    requires_primary_source = any(task.purpose in {"primary_source", "original_source"} for task in tasks)
    requires_recent_evidence = any(task.purpose == "recent_update" for task in tasks)
    requires_counter_evidence = any(task.purpose == "counter_evidence" for task in tasks)

    plan = ResearchPlan(
        claim_id=claim_id,
        research_goal=research_goal,
        priority=priority,
        claim_type=str(claim.get("type") or "general_factual_claim"),
        requires_primary_source=requires_primary_source,
        requires_recent_evidence=requires_recent_evidence,
        requires_counter_evidence=requires_counter_evidence,
        tasks=tasks,
    )
    return plan.to_dict()


def plan_research_for_claims(claims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [plan_research_for_claim(claim) for claim in claims if isinstance(claim, dict)]
