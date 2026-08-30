from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol

from app.services.research_planner import plan_research_for_claim
from app.services.web_search import TavilySearchProvider, fetch_source_content, normalize_url


class SearchProvider(Protocol):
    def search(self, query: str, search_depth: str = "basic", max_results: int = 3) -> List[Dict[str, Any]]:
        ...


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _unique_preserve_order(values: List[str]) -> List[str]:
    seen: List[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen


def _result_limit(priority: str) -> int:
    priority = (priority or "MEDIUM").upper()
    if priority == "HIGH":
        return 3
    if priority == "LOW":
        return 1
    return 2


def _fetch_limit(priority: str) -> int:
    priority = (priority or "MEDIUM").upper()
    if priority == "HIGH":
        return 2
    return 1


@dataclass
class EvidenceRecord:
    evidence_id: str
    claim_id: str
    task_id: str
    parent_claim_id: Optional[str]
    claim_fragment_id: Optional[str]
    url: str
    title: str
    source_name: str
    published_at: Optional[str]
    retrieved_at: str
    query: str
    purpose: str
    source_type: str
    content_status: str
    relevant_text: str
    snippet: str
    notes: str = ""
    search_rank: Optional[int] = None
    final_url: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TaskExecution:
    task_id: str
    claim_id: str
    purpose: str
    query: str
    status: str
    result_count: int = 0
    fetched_count: int = 0
    duplicate_count: int = 0
    error_type: Optional[str] = None
    message: Optional[str] = None
    duration_seconds: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EvidenceBundle:
    claim_id: str
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    task_results: List[Dict[str, Any]] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "evidence": self.evidence,
            "task_results": self.task_results,
            "stats": self.stats,
        }


def _safe_text(value: Any) -> str:
    return str(value or "").strip()


def _task_limit(task: Dict[str, Any], priority: str) -> int:
    base = _result_limit(priority)
    purpose = _safe_text(task.get("purpose"))
    if purpose in {"counter_evidence", "supporting_evidence", "primary_source", "original_source"}:
        return max(base, 2 if priority != "LOW" else 1)
    return base


def _should_fetch(task: Dict[str, Any], priority: str, rank: int) -> bool:
    # Tavily already returns content snippets (100-500 chars) which are sufficient
    # for fact-checking. Skipping slow external HTTP fetches reduces per-claim time
    # from ~40s down to ~5-8s with no meaningful loss in verification quality.
    return False


def _extract_snippet(result: Dict[str, Any], fetched_text: str) -> str:
    if fetched_text:
        return fetched_text[:1200]
    return _safe_text(result.get("content"))[:1200]


import concurrent.futures
import threading

MAX_CONCURRENT_RESEARCH = 5


def _normalize_semantic_query(query: str) -> str:
    """Normalize query by collapsing whitespace and lowercasing."""
    return re.sub(r"\s+", " ", _safe_text(query).lower().strip())


def execute_research_for_claim(
    claim: Dict[str, Any],
    search_provider: Optional[SearchProvider] = None,
    fetcher=fetch_source_content,
) -> Dict[str, Any]:
    search_provider = search_provider or TavilySearchProvider()
    plan = claim.get("research_plan") or plan_research_for_claim(claim)
    tasks = [task for task in plan.get("tasks", []) if isinstance(task, dict)]
    claim_id = _safe_text(claim.get("claim_id")) or "claim_unknown"
    priority = _safe_text(plan.get("priority") or claim.get("importance") or "MEDIUM").upper()

    started = datetime.now(timezone.utc)

    print(f"[AI][research_start] claim={claim_id} priority={priority} planned_tasks={len(tasks)}")

    # ---------------------------------------------------------------
    # TASK CAP — cap research tasks per claim to limit wall-clock time.
    # Policy: HIGH → max 8 tasks, MEDIUM → max 5 tasks, LOW → max 3 tasks
    # For compound claims the cap is multiplied by the number of atomic
    # fragments so that each fragment receives independent research coverage.
    # ---------------------------------------------------------------
    MAX_TASKS: Dict[str, int] = {"HIGH": 8, "MEDIUM": 5, "LOW": 3}
    base_task_cap = MAX_TASKS.get(priority, 5)
    # Count distinct fragment IDs to detect compound claims
    fragment_ids_in_tasks = {t.get("claim_fragment_id") for t in tasks if isinstance(t, dict) and t.get("claim_fragment_id")}
    num_fragments = max(len(fragment_ids_in_tasks), 1)
    task_cap = base_task_cap * num_fragments
    if len(tasks) > task_cap:
        print(f"[AI][task_cap] claim={claim_id} original_tasks={len(tasks)} capped={task_cap} priority={priority} fragments={num_fragments}")
        tasks = tasks[:task_cap]

    # Deduplicate tasks by normalised query to avoid identical API calls
    seen_queries: set[str] = set()
    deduped_tasks: List[Dict[str, Any]] = []
    for t in tasks:
        q_norm = _safe_text(t.get("query")).lower().strip()
        if q_norm and q_norm not in seen_queries:
            seen_queries.add(q_norm)
            deduped_tasks.append(t)
    if len(deduped_tasks) < len(tasks):
        print(f"[AI][task_dedup] claim={claim_id} before={len(tasks)} after={len(deduped_tasks)}")
    tasks = deduped_tasks

    # Shared thread-safe query cache for semantic query deduplication
    query_cache: Dict[str, List[Dict[str, Any]]] = {}
    cache_lock = threading.Lock()

    def _execute_task_worker(task_index: int, task: Dict[str, Any]):
        task_id = _safe_text(task.get("task_id")) or f"{claim_id}_task_{task_index + 1:02d}"
        query = _safe_text(task.get("query"))
        purpose = _safe_text(task.get("purpose"))
        task_started = datetime.now(timezone.utc)

        if not query:
            return (
                task_index,
                TaskExecution(
                    task_id=task_id, claim_id=claim_id, purpose=purpose, query=query,
                    status="failed", error_type="empty_query", message="Research task query was empty", duration_seconds=0.0
                ).to_dict(),
                []
            )

        sem_key = _normalize_semantic_query(query)
        results: List[Dict[str, Any]] = []
        is_cached = False

        with cache_lock:
            if sem_key in query_cache:
                results = query_cache[sem_key]
                is_cached = True

        if not is_cached:
            try:
                results = search_provider.search(query=query, search_depth="basic", max_results=_task_limit(task, priority))
                with cache_lock:
                    query_cache[sem_key] = results
            except Exception as exc:
                task_duration = (datetime.now(timezone.utc) - task_started).total_seconds() * 1000
                print(f"[AI][TIMEOUT/SEARCH_ERROR] claim={claim_id} task_id={task_id} layer=TAVILY_SEARCH_API duration_ms={task_duration:.2f} error=\"{exc}\"")
                return (
                    task_index,
                    TaskExecution(
                        task_id=task_id, claim_id=claim_id, purpose=purpose, query=query,
                        status="failed", error_type="search_failed", message=str(exc), duration_seconds=task_duration / 1000.0
                    ).to_dict(),
                    []
                )

        if not isinstance(results, list):
            task_duration = (datetime.now(timezone.utc) - task_started).total_seconds() * 1000
            return (
                task_index,
                TaskExecution(
                    task_id=task_id, claim_id=claim_id, purpose=purpose, query=query,
                    status="failed", error_type="malformed_search_result", message="Search provider returned a non-list result", duration_seconds=task_duration / 1000.0
                ).to_dict(),
                []
            )

        raw_evidence_records = []
        task_result_count = 0
        task_fetched_count = 0

        for rank, result in enumerate(results, start=1):
            if not isinstance(result, dict):
                continue
            url = normalize_url(_safe_text(result.get("url")))
            if not url:
                continue

            title = _safe_text(result.get("title")) or "Unknown"
            snippet = _safe_text(result.get("content"))
            published_at = _safe_text(result.get("published_date")) or None
            source_type_list = task.get("preferred_source_types") or []
            source_type = _safe_text(source_type_list[0]) if source_type_list else "authoritative_source"

            fetch_result = {"status": "failed", "content": "", "message": "", "error_type": "fetch_skipped", "final_url": url}
            if _should_fetch(task, priority, rank) and fetcher:
                fetch_result = fetcher(url)

            content_status = "fetched" if fetch_result.get("status") == "ok" and fetch_result.get("content") else "search_result_only"
            relevant_text = _extract_snippet(result, _safe_text(fetch_result.get("content")))
            notes = ""
            if fetch_result.get("status") != "ok":
                notes = f"Fetch unavailable: {fetch_result.get('error_type') or 'unknown'}"
            elif fetch_result.get("content_type"):
                notes = f"Fetched content-type: {fetch_result.get('content_type')}"

            raw_evidence_records.append({
                "task_id": task_id,
                "parent_claim_id": _safe_text(task.get("parent_claim_id")) or None,
                "claim_fragment_id": _safe_text(task.get("claim_fragment_id")) or None,
                "url": url,
                "title": title,
                "published_at": published_at,
                "query": query,
                "purpose": purpose,
                "source_type": source_type,
                "content_status": content_status,
                "relevant_text": relevant_text,
                "snippet": snippet[:1200],
                "notes": notes,
                "rank": rank,
                "final_url": _safe_text(fetch_result.get("final_url")) or url,
                "is_fetched": fetch_result.get("status") == "ok" and bool(fetch_result.get("content"))
            })
            task_result_count += 1
            if fetch_result.get("status") == "ok" and fetch_result.get("content"):
                task_fetched_count += 1

        task_duration = (datetime.now(timezone.utc) - task_started).total_seconds() * 1000
        print(f"[AI][research_search] claim={claim_id} task_id={task_id} purpose={purpose} duration_ms={task_duration:.2f} results={task_result_count} cached={is_cached}")

        exec_dict = TaskExecution(
            task_id=task_id, claim_id=claim_id, purpose=purpose, query=query,
            status="completed" if task_result_count else "empty",
            result_count=task_result_count, fetched_count=task_fetched_count, duplicate_count=0,
            duration_seconds=task_duration / 1000.0
        ).to_dict()

        return (task_index, exec_dict, raw_evidence_records)

    # Execute tasks with bounded concurrency (MAX_CONCURRENT_RESEARCH = 5)
    task_outputs = [None] * len(tasks)
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONCURRENT_RESEARCH) as executor:
        futures = [executor.submit(_execute_task_worker, idx, task) for idx, task in enumerate(tasks)]
        for future in concurrent.futures.as_completed(futures):
            idx, exec_dict, raw_ev_records = future.result()
            task_outputs[idx] = (exec_dict, raw_ev_records)

    # Reassemble results deterministically in exact task order
    evidence: List[Dict[str, Any]] = []
    task_results: List[Dict[str, Any]] = []
    seen_urls: set[str] = set()
    evidence_index = 1
    total_searches = len(query_cache)
    total_fetched = 0
    total_duplicates = 0

    for exec_dict, raw_ev_records in task_outputs:
        if exec_dict is None:
            continue
        task_results.append(exec_dict)

        task_dups = 0
        for item in raw_ev_records:
            url = item["url"]
            if url in seen_urls:
                total_duplicates += 1
                task_dups += 1
                continue
            seen_urls.add(url)

            evidence.append(
                EvidenceRecord(
                    evidence_id=f"evidence_{evidence_index:04d}",
                    claim_id=claim_id,
                    task_id=item["task_id"],
                    parent_claim_id=item["parent_claim_id"],
                    claim_fragment_id=item["claim_fragment_id"],
                    url=url,
                    title=item["title"],
                    source_name=item["title"],
                    published_at=item["published_at"],
                    retrieved_at=_utc_now_iso(),
                    query=item["query"],
                    purpose=item["purpose"],
                    source_type=item["source_type"],
                    content_status=item["content_status"],
                    relevant_text=item["relevant_text"],
                    snippet=item["snippet"],
                    notes=item["notes"],
                    search_rank=item["rank"],
                    final_url=item["final_url"]
                ).to_dict()
            )
            evidence_index += 1
            if item["is_fetched"]:
                total_fetched += 1

        exec_dict["duplicate_count"] = task_dups

    total_claim_research_ms = (datetime.now(timezone.utc) - started).total_seconds() * 1000
    print(f"[AI][research_end] claim={claim_id} duration_ms={total_claim_research_ms:.2f} unique_queries={len(query_cache)} total_evidence={len(evidence)}")

    bundle = EvidenceBundle(
        claim_id=claim_id,
        evidence=evidence,
        task_results=task_results,
        stats={
            "priority": priority,
            "total_tasks": len(tasks),
            "searches_performed": total_searches,
            "evidence_records": len(evidence),
            "fetched_sources": total_fetched,
            "duplicate_sources": total_duplicates,
            "execution_seconds": total_claim_research_ms / 1000.0,
        },
    )
    return bundle.to_dict()


def execute_research_for_claims(
    claims: List[Dict[str, Any]],
    search_provider: Optional[SearchProvider] = None,
    fetcher=fetch_source_content,
) -> List[Dict[str, Any]]:
    return [
        execute_research_for_claim(claim, search_provider=search_provider, fetcher=fetcher)
        for claim in claims
        if isinstance(claim, dict)
    ]
