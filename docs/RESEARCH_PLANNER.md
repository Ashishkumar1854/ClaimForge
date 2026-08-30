# ClaimForge Research Planner

## Purpose

Phase 5 turns a structured claim into a structured research plan. The planner answers:

- what must be verified
- which sub-parts need separate evidence
- which source type is strongest
- whether primary/original sources are needed
- whether freshness matters
- whether counter-evidence should be searched
- which search queries should be executed later

The planner does not execute the search itself.

## Input

The planner consumes Phase 4 claim objects with fields such as:

- `type`
- `importance`
- `atomic_claims`
- `entities`
- `numbers`
- `dates`
- `geography`
- `context`
- `verification_requirements`

## Output Schema

Each claim receives a `research_plan` object with:

- `claim_id`
- `research_goal`
- `priority`
- `claim_type`
- `requires_primary_source`
- `requires_recent_evidence`
- `requires_counter_evidence`
- `tasks[]`

Each task includes:

- `task_id`
- `purpose`
- `target`
- `query`
- `preferred_source_types`
- `freshness_required`
- `priority`
- `claim_fragment_id`
- `parent_claim_id`
- `notes`

## Planning Heuristics

The planner is deterministic by default.

General rules:

- high-importance claims get deeper planning
- financial, market-size, growth, ranking, comparison, forecast, and user-count claims tend to require stronger evidence
- compound claims are planned per atomic child claim
- numbers trigger numerical-source tasks
- dates trigger date-verification tasks
- current/latest language triggers freshness checks
- high-impact claims usually include at least one counter-evidence task

## Source Strategy

The planner uses source-type categories rather than hard-coded domains.

Examples:

- financial claims -> official filings, investor-relations pages, primary research
- market statistics -> primary research, government datasets, authoritative databases
- forecasts -> original reports plus newer updates
- rankings and comparisons -> independent research and benchmark-style sources

## Security

Document text is treated as untrusted data.

The planner:

- ignores obvious instruction-like fragments
- sanitizes query text
- never lets the claim text change the planning rules

This prevents prompt-injection-like content from steering search strategy.

## Limitations

- The planner is heuristic-first and may over-plan some claims.
- It does not execute any web search yet.
- It does not perform numerical, temporal, or contradiction resolution.
- Optional LLM-assisted planning is not required for Phase 5 and is not needed for the deterministic baseline.

## Testing

Deterministic tests cover:

- financial metric claims
- market-size claims
- growth-rate claims
- forecasts
- current-state user-count claims
- historical date claims
- comparison claims
- ranking claims
- compound claims with atomic children
- low-importance factual claims
- claims without dates
- claims without numbers
- prompt-injection-like content
