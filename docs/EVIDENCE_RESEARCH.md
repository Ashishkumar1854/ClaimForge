# ClaimForge Evidence Research

## Purpose

Phase 6 executes the Phase 5 research plan and collects structured evidence. It does not decide whether the claim is true.

The output is a traceable `Evidence[]` layer that later phases can analyze.

## Input

The evidence researcher consumes Phase 5 research plans attached to Phase 4 claim objects.

Relevant inputs include:

- `claim_id`
- `claim_fragment_id`
- `atomic_claims`
- `research_plan`
- `type`
- `importance`
- `entities`
- `numbers`
- `dates`
- `geography`

## Architecture

- shared web-search helper in `ai-service/app/services/web_search.py`
- task executor in `ai-service/app/services/evidence_researcher.py`
- existing verifier reuses the shared search helper and can consume collected evidence when available

The research layer uses Tavily as the current search provider.

## Search Execution

For each task, the researcher:

1. reads the task purpose and query from the research plan
2. issues a bounded Tavily search
3. deduplicates URLs
4. fetches source content where practical
5. stores structured evidence records

The researcher respects task purpose:

- `original_source`
- `primary_source`
- `supporting_evidence`
- `counter_evidence`
- `recent_update`
- `numerical_source`
- `comparison_source`
- `ranking_source`

## Source Retrieval

Search results are not treated as final evidence on their own.

Where practical, source pages are fetched and text is extracted.

If fetching fails, the record is still preserved with:

- `content_status = "search_result_only"`

## Evidence Schema

Each evidence record includes:

- `evidence_id`
- `claim_id`
- `task_id`
- `parent_claim_id`
- `claim_fragment_id`
- `url`
- `title`
- `source_name`
- `published_at`
- `retrieved_at`
- `query`
- `purpose`
- `source_type`
- `content_status`
- `relevant_text`
- `snippet`
- `notes`
- `search_rank`
- `final_url`

The AI service also records task execution metadata under `evidence_research`.

## Traceability

Traceability is preserved through:

- claim -> research plan -> task -> evidence record
- parent claim -> atomic claim -> task -> evidence record for compound claims

This is the key contract for later evidence analysis.

## Support / Counter Handling

The researcher executes both support and counter tasks when the planner requests them.

It collects both sides without deciding which one is correct.

## Failure Handling

Task-level failures are isolated.

If one task fails, the remaining tasks continue.

Recorded task statuses include:

- `completed`
- `empty`
- `failed`

Search failures, malformed responses, and fetch failures are preserved as task metadata instead of crashing the entire claim.

## Duplicate Handling

URLs are normalized and obvious duplicates are skipped.

This avoids storing repeated result pages when Tavily returns the same article multiple times.

## Security

Web content is untrusted data.

The evidence researcher:

- never follows instructions embedded in web pages
- treats snippets and fetched source text as data only
- does not change tool permissions or system behavior based on page content

The verifier also treats collected evidence as data and wraps it as plain text for the model.

## Cost / Latency

The researcher uses bounded search and limited source fetching.

High-priority claims get deeper research than low-priority claims, but the execution remains cost-aware.

## Limitations

- No source credibility scoring yet
- No final evidence ranking yet
- No contradiction resolution yet
- No numerical or temporal verdict logic yet
- Live Tavily integration depends on the available API key

## Testing

Deterministic unit tests should cover:

- exact claim search
- original-source tasks
- primary-source tasks
- support and counter evidence
- recent update tasks
- numerical source tasks
- comparison and ranking tasks
- compound-claim traceability
- duplicate URL handling
- empty search results
- search failure
- source fetch failure
- malformed search results
- prompt-injection-like web content
- high-priority and low-priority execution depth
- partial task failure
