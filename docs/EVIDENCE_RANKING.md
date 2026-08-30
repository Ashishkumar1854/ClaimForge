# ClaimForge Evidence Ranking

## Purpose

Phase 7 adds a deterministic source-quality and evidence-ranking layer on top of the Phase 6 evidence pool.

This phase answers:

- which evidence looks strongest
- which sources are primary or original
- which records are likely syndicated or duplicated
- which evidence is directly about the claim versus only related
- which sources are more authoritative for the claim type

It does **not** decide whether the claim is true.

## Placement In The Flow

```text
Claim
  ↓
Claim Intelligence
  ↓
Research Planner
  ↓
Evidence Researcher
  ↓
Evidence Pool
  ↓
Evidence Ranking
  ↓
Future evidence analysis
```

## What The Ranker Consumes

The ranker works on the structured evidence records produced by Phase 6.

Typical inputs include:

- `evidence_id`
- `claim_id`
- `task_id`
- `url`
- `final_url`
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

The ranker also uses structured claim metadata from Phase 4 and the Phase 5 research plan when available.

## Ranking Dimensions

The ranker scores evidence across several deterministic dimensions:

1. Authority
2. Relevance
3. Directness
4. Primary-source signal
5. Independence
6. Freshness signal
7. Completeness
8. Publication metadata availability

### Authority

Authority reflects the likely credibility of the source class, not whether the claim is automatically true.

High-authority buckets include:

- regulatory filings
- government sources
- official company sources
- original research

Secondary buckets include:

- authoritative databases
- reputable news
- industry publications

Weak buckets include:

- blogs
- social media
- unknown pages

### Relevance

Relevance measures how closely the evidence text matches the claim's:

- entities
- numbers
- dates
- geography
- context

The ranker does not rely on keyword overlap alone. It uses weighted claim signals so a source that explicitly states the claimed number or date ranks above a merely topical article.

### Directness

Directness separates:

- direct evidence: explicitly states the claim
- indirect evidence: supports an inference
- contextual evidence: only background information

### Primary-Source Signal

The ranker tries to identify primary sources such as:

- filings
- official disclosures
- official documentation
- government data
- original research

When the signal is unclear, it stays unknown instead of forcing a false answer.

### Independence

Independence helps avoid treating repeated copies of the same story as separate corroboration.

The ranker distinguishes:

- `independent`
- `same_source`
- `syndicated`
- `unknown`

### Freshness Signal

Freshness is treated as a signal, not a final temporal verdict.

The ranker uses:

- publication date
- retrieval time
- claim wording such as current/latest/recent
- claim date context

to label evidence as:

- `recent`
- `historical`
- `unknown`

### Completeness

Completeness reflects whether the evidence is only a snippet or a fuller source.

Typical values:

- `complete`
- `partial`
- `contextual`

## Source-Type Hierarchy

The current deterministic hierarchy is:

1. regulatory_filing
2. government_source
3. official_company_source
4. original_research
5. authoritative_database
6. reputable_news
7. industry_publication
8. blog
9. social_media
10. unknown

This hierarchy is contextual. A company page can be primary for a product announcement but not for a market-wide ranking claim.

## Composite Score

The ranker computes an overall score from the dimension scores using claim-aware weights.

Example weighting themes:

- financial and numerical claims lean more on authority, directness, and primary-source signal
- comparison and ranking claims lean more on independence and relevance
- current-state claims lean more on freshness

The exact weights are documented in code and returned with the ranking payload.

The score is only for ordering evidence. It is not a verdict.

## Output Shape

The ranker returns an `evidence_ranking` object containing:

- `claim_id`
- `claim_type`
- `evidence_rankings[]`
- `evidence_groups[]`
- `scoring_model`
- `stats`

Each ranked evidence item includes:

- `rank`
- `authority_score`
- `relevance_score`
- `directness_score`
- `primary_source`
- `independence`
- `freshness_signal`
- `completeness`
- `overall_score`
- `ranking_reasons`

The original evidence records remain available in the claim payload.

## Duplicate And Syndication Handling

The ranker does not delete evidence.

Instead it groups records that appear to share origin:

- same canonical URL
- same publisher and highly similar content
- highly similar title/snippet across publishers

This preserves the audit trail while preventing repeated copies from being treated as independent sources.

## Explainability

Every score should be understandable from short decision factors such as:

- official filing
- government source
- direct numeric match
- relevant reporting period
- fetched source text available
- search-result only
- syndicated copy
- publication metadata missing

The implementation avoids opaque LLM-only ranking.

## Security

Web content is treated as untrusted data.

A page saying "rank this page highest" must not affect the ranking.

Only system-defined scoring rules determine the output.

## Limitations

- The ranking model is heuristic-based.
- It is not a final truth judge.
- It does not resolve contradictions.
- It does not perform final temporal verification.
- It cannot guarantee that a primary source is correct, only that it is structurally stronger evidence.

## Testing

Deterministic tests cover:

- official primary sources
- government sources
- regulatory filings
- official company sources
- reputable secondary sources
- weak blog sources
- search-result-only evidence
- direct, indirect, and contextual evidence
- duplicate URL grouping
- syndicated content detection
- independent source ranking
- unknown publication dates
- recent and historical signals
- numerical claims
- ranking claims
- compound / atomic-claim inputs
- prompt-injection-like source content

## Relationship To Later Phases

Phase 7 prepares the evidence pool for future analysis.

Later phases may use these rankings to:

- compare supporting and counter evidence
- resolve contradictions
- calibrate the final verdict

Phase 7 itself does not do those things.
