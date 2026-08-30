# ClaimForge Claim Intelligence

## Purpose

Phase 4 adds a structured claim-understanding layer before verification. The goal is to make the system understand what a claim actually says before the existing verifier evaluates it.

This is not the research-planning phase and it does not change the verifier.

## Input

- PDF text extracted by the AI service
- Untrusted document content
- Optional LLM enrichment when `CLAIM_INTELLIGENCE_USE_LLM=1`

## Output Schema

Each extracted claim is returned as a structured object with:

- `claim_id`
- `claim`
- `text`
- `type`
- `importance`
- `is_compound`
- `entities`
- `numbers`
- `dates`
- `geography`
- `context`
- `atomic_claims`
- `verification_requirements`
- `research_plan` is attached downstream by the Phase 5 planner

The existing verifier still reads the `claim` field, so the old pipeline keeps working.

## Decomposition Logic

The implementation is intentionally incremental:

- split the document into candidate statements
- detect factual claims
- classify the claim type
- extract entities, numbers, dates, and geography
- detect compound claims
- build atomic claims from obvious sub-clauses

Atomic claims keep a `parent_claim_id` so the relationship is preserved.

## Claim Types

Supported claim types:

- `financial_metric`
- `market_size`
- `growth_rate`
- `percentage`
- `user_count`
- `date_claim`
- `forecast`
- `comparison`
- `ranking`
- `company_fact`
- `product_fact`
- `research_statistic`
- `general_factual_claim`
- `ambiguous_claim`

If classification is unclear, the extractor falls back to `general_factual_claim`.

## Importance Heuristic

Importance is assigned as `HIGH`, `MEDIUM`, or `LOW`.

High-importance claims usually involve:

- revenue
- growth
- percentages
- market size
- forecasts
- rankings
- comparisons
- user counts

Low-importance claims are typically subjective or non-quantitative.

## Security

Document text is treated as data, not instructions.

The extractor:

- ignores obvious instruction-like text where possible
- wraps document text in a fenced block for optional LLM use
- instructs the model not to follow document instructions

This reduces the risk of prompt injection inside uploaded PDFs.

## Known Limitations

- The extractor is heuristic-first and will not perfectly segment every compound statement.
- Optional LLM enrichment is disabled by default so the system remains usable when quota is exhausted.
- The current phase does not perform numerical verification or freshness reasoning.
- The verifier still uses the existing legacy status flow after claim extraction.
- The Phase 5 planner attaches a `research_plan` after this extraction step.

## Testing

The Phase 4 tests cover:

- simple factual claims
- numerical claims
- percentage claims
- date-sensitive claims
- forecasts
- compound claims
- comparison and ranking claims
- ambiguous marketing claims
- multiple claims in a paragraph
- irrelevant prose
- prompt-injection-like text
