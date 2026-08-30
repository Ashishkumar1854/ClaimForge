# Phase 8 - Adversarial Evidence Analysis

## Purpose

Phase 8 adds a deterministic adversarial layer on top of the existing ClaimForge pipeline. Its job is to examine the evidence pool from multiple angles and separate:

- evidence that supports a claim fragment
- evidence that challenges a claim fragment
- evidence that is related but not decisive

This phase is intentionally not a final verdict engine. It prepares the system for stronger review by highlighting conflicts, weak spots, and research gaps.

## Baseline Inputs

Phase 8 consumes the existing structured outputs already produced by earlier phases:

- Phase 4 atomic claims
- Phase 6 evidence records
- Phase 7 evidence ranking

It does not replace those phases.

## What It Produces

The analysis output is stored as `evidence_analysis` and includes:

- `supporting_evidence`
- `challenging_evidence`
- `neutral_evidence`
- `evidence_balance`
- `atomic_claims`
- `additional_research_needed`
- `analysis_reasons`
- `stats`

Each relation includes structured fields such as:

- evidence id
- claim fragment id
- role
- support or challenge type
- severity
- weight
- directness
- independence
- evidence group id
- explanation
- concerns

## Reasonable Baseline Behavior

The analysis is deterministic and uses the same claim context that the earlier phases already extracted. It looks for:

- direct support from text, numbers, dates, or geography
- direct contradiction
- numerical mismatch
- temporal mismatch
- scope mismatch
- definition mismatch
- ranking conflict
- forecast disagreement
- stale evidence for current-state claims
- source dependence concerns when support comes from the same source or syndicated copies

This is a reasonable baseline because it mirrors how a careful human analyst would separate corroboration from contradiction before making a final judgment.

## What It Does Not Do

Phase 8 does not:

- produce final verdicts
- produce confidence scores
- replace the verifier
- perform a final judge step
- rank sources globally
- invent new evidence
- claim that ambiguity is certainty

## Evidence Balance Method

The phase computes a simple evidence balance summary based on support and challenge strength.

Typical signals include:

- `strongly_supporting`
- `supporting`
- `mixed`
- `challenging`
- `strongly_challenging`
- `insufficient`

The balance is meant for analysis and follow-up, not for final status.

## Additional Research Suggestions

When the evidence is weak, contradictory, or overly dependent on one source family, Phase 8 suggests follow-up research such as:

- `supporting_evidence`
- `counter_evidence`
- `numerical_source`
- `date_verification`
- `comparison_source`
- `ranking_source`

These suggestions are advisory only.

## Determinism

The implementation is mostly rule-based and deterministic so it can be tested without depending on model outputs. That makes it suitable as a baseline audit layer and easier to evaluate in isolation.

## Limitations

- It cannot fully resolve semantic nuance.
- It may under-detect contradictions expressed in very indirect language.
- It still depends on the quality of upstream claim decomposition and evidence retrieval.
- It is not a substitute for the later verifier or final judge phases.

## Storage

The backend can persist the output alongside the claim record through the `evidence_analysis` field.

## Run Order

The current flow is:

1. PDF extraction
2. Claim extraction
3. Research planning
4. Evidence research
5. Evidence ranking
6. Adversarial evidence analysis
7. Verification

## Current Status

Phase 8 is implemented as a structured analysis layer only. It is not a final decision system.
