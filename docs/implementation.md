# ClaimForge — Implementation Changelog

This document records the complete engineering progression of ClaimForge (ClaimForge), connecting every major architectural iteration to observed failure modes, empirical measurements, root causes, changes implemented, and verification results.

---

## Iteration 1 — Baseline Single-Pass LLM Verification
- **Problem Observed**: Naive single-pass LLM fact-checking collapsed into majority voting (`10 blogs > 1 primary filing`), failed to recognize date/scale context, produced false positives on regional vs global data, and hallucinated false verdicts on unverified future forecasts.
- **Evidence / Measurement**: Initial baseline prompt execution failed on compound claims and numerical scale differences.
- **Root Cause**: Single LLM prompt lacked structured evidence collection, source tiering, and deterministic mathematical verification.
- **Change Implemented**: Formulated requirement for a multi-stage, evidence-driven pipeline separating research, ranking, numerical verification, and judging.
- **Result**: Baseline architecture established; highlighted need for Phase 4 Atomic Claim Intelligence.

---

## Iteration 2 — Phase 4: Claim Intelligence & Decomposition
- **Problem Observed**: Complex sentences containing multiple sub-assertions (e.g. "Company launched product X in 2021 and reached $1B revenue in 2023") received binary verdicts that masked partial inaccuracies.
- **Evidence / Measurement**: Multi-assertion claims failed test coverage in initial benchmarks.
- **Root Cause**: Claims were evaluated as monolithic text blocks without structural parsing.
- **Change Implemented**: Created `claim_intelligence.py` to extract structured JSON claims, classify claim type (financial, temporal, growth rate, comparison, forecast), and split compound statements into atomic sub-claims.
- **Result**: Every sub-assertion is evaluated independently before compound aggregation.

---

## Iteration 3 — Phase 5: Research Strategy Planning
- **Problem Observed**: Unstructured search queries returned noisy press coverage instead of regulatory filings or counter-evidence.
- **Evidence / Measurement**: Generic searches returned 0 primary sources on financial claims.
- **Root Cause**: Search queries did not target specific evidence purposes (exact claim, primary filing, dates, counter-evidence).
- **Change Implemented**: Implemented `research_planner.py` to generate purpose-driven research tasks tailored to claim type and extracted entities.
- **Result**: Target search plans generated for primary sources, historical dates, and numerical verification.

---

## Iteration 4 — Phase 6: Task-Driven Evidence Research
- **Problem Observed**: External search results contained duplicate syndicated articles and unhandled network errors.
- **Evidence / Measurement**: Live Tavily calls broke pipeline when network latency spiked.
- **Root Cause**: Lack of task isolation and fallback result building.
- **Change Implemented**: Developed `evidence_researcher.py` with Tavily search integration, URL deduplication, and task-level error isolation.
- **Result**: Robust evidence pool built with metadata preservation.

---

## Iteration 5 — Phase 7: Evidence Ranking & Authority Tiering
- **Problem Observed**: Syndicated blog posts outranked official SEC filings due to SEO keyword frequency.
- **Evidence / Measurement**: High keyword density blog outscored SEC 10-K filing in raw similarity.
- **Root Cause**: Similarity search ignores domain authority, primary source status, and publication tiering.
- **Change Implemented**: Created `evidence_ranking.py` to score source authority (Tier 1 Regulatory/Government, Tier 2 Reputable News, Tier 3 Blogs) and group syndicated content.
- **Result**: Primary regulatory disclosures strictly outrank secondary news and syndicated blogs.

---

## Iteration 6 — Phase 8: Adversarial Evidence Analysis
- **Problem Observed**: Single-sided web research confirmed confirmation bias by only finding supporting snippets.
- **Evidence / Measurement**: False claims with online echo chambers were erroneously marked VERIFIED.
- **Root Cause**: Lack of explicit counter-evidence search and balance auditing.
- **Change Implemented**: Built `adversarial_analysis.py` to segregate supporting vs challenging evidence pools for every atomic claim.
- **Result**: Unresolved conflicts trigger explicit contradiction resolution rather than silent confirmation.

---

## Iteration 7 — Phase 9: Deterministic Numerical & Temporal Verification
- **Problem Observed**: Numbers in different scales ($5B vs $5,000M), currencies (€ vs $), or growth rates were miscompared or ignored by LLMs.
- **Evidence / Measurement**: Scale conversion failures on crore/lakh and billion/million.
- **Root Cause**: Natural language models struggle with exact scale multiplier arithmetic.
- **Change Implemented**: Created `numerical_temporal_verifier.py` with zero-LLM deterministic normalization for currency, K/M/B/T/crore/lakh, growth formulas, and date ranges.
- **Result**: Deterministic numeric & temporal findings with reproducible formulas.

---

## Iteration 8 — Phase 10: 17-Dimension Contradiction Resolution
- **Problem Observed**: Conflicting evidence items (e.g. global revenue vs regional revenue) caused false `FALSE` verdicts.
- **Evidence / Measurement**: Regional data mismatch flagged as direct factual contradiction.
- **Root Cause**: Scope, denominator, and reporting period differences were treated as factual errors.
- **Change Implemented**: Developed `contradiction_resolver.py` to evaluate conflicts across 17 deterministic dimensions (scope, geography, timeframe, methodology, definition).
- **Result**: Contextual differences are reconciled without resorting to majority voting.

---

## Iteration 9 — Phase 11: Final Verification Judge
- **Problem Observed**: Ad-hoc verdict logic produced inconsistent outputs across claim archetypes.
- **Evidence / Measurement**: Forecast claims marked FALSE instead of INSUFFICIENT_EVIDENCE.
- **Root Cause**: Lack of strict decision precedence policy.
- **Change Implemented**: Implemented `final_judge.py` enforcing strict precedence: Unresolved Contradiction > Material Direct Refutation (`FALSE`) > Partial Misstatement (`INACCURATE`) > Direct Support (`VERIFIED`) > Neutral Uncertainty (`INSUFFICIENT_EVIDENCE`).
- **Result**: Consistent, auditable verdicts with clear explanation text.

---

## Iteration 10 — Claim Extraction Optimization (57 → 15 Claims)
- **Problem Observed**: Test PDF generated 57 noisy claims (including headers and boilerplate), causing excessive pipeline runtime and Express timeouts (300,000ms).
- **Evidence / Measurement**: Diagnostic run extracted 57 claims on a 2-page verification PDF with 15 intended claims.
- **Root Cause**: Overly greedy prompt extraction in `claim_extractor.py` captured formatting fragments.
- **Change Implemented**: Refined prompt constraints and entity filtering in `claim_extractor.py` to extract exactly intended factual assertions.
- **Result**: Claim count reduced from 57 → 15 intended claims, preserving 100% test PDF coverage.

---

## Iteration 11 — Parallel Claim Concurrency Optimization
- **Problem Observed**: Claims were evaluated sequentially (`max_workers=1` in thread pool), taking 240s+ and causing claims 7–15 to hit budget timeouts.
- **Evidence / Measurement**: Claims 7-15 returned `PIPELINE_BUDGET_EXHAUSTED`.
- **Root Cause**: Sequential `for` loop awaited futures one by one instead of fanning out.
- **Change Implemented**: Fanned out claim evaluation in `analyze.py` across `ThreadPoolExecutor(max_workers=5)` and disabled redundant raw HTTP content fetching (Tavily snippets provided sufficient text).
- **Result**: Total processing duration dropped from ~240s to ~37.28s for all 15 claims.

---

## Iteration 12 — Numeric Context Compatibility Classifier
- **Problem Observed**: `verify_claim_numerics()` compared every claim number against every evidence number, pairing `$383B revenue` with `30 employees`, `24 hours`, `1,337 IDs`.
- **Evidence / Measurement**: Summary reported "454 Numeric Checks" with hundreds of noisy comparisons.
- **Root Cause**: Absence of metric family and context compatibility checks before pairing numbers.
- **Change Implemented**: Added `classify_numeric_pair()` in `numeric_verifier.py` with 6 deterministic rules (currency check, percentage/absolute alignment, metric family matching, scale ratio check).
- **Result**: Noisy number comparisons eliminated; only contextually compatible metric pairs are compared.

---

## Iteration 13 — Primary Source Metadata Propagation
- **Problem Observed**: Results UI reported "0 Primary Sources" even when official SEC 10-K filings were present in evidence.
- **Evidence / Measurement**: Frontend checked top-level `claim.evidence[].primary_source` which was undefined.
- **Root Cause**: `evidence_ranking.py` computed primary source status inside ranked entries but did not propagate annotations back to the top-level evidence records.
- **Change Implemented**: Written `primary_source`, `source_type_bucket`, and `source_tier` directly onto evidence dicts in `evidence_ranking.py` and merged in `analyze.py`.
- **Result**: Primary source counts accurately reflect SEC filings and government datasets.

---

## Iteration 14 — Executive Results Report UI Redesign
- **Problem Observed**: Results page exposed hundreds of raw audit rows and debug panels by default.
- **Evidence / Measurement**: User feedback indicated the report looked like a developer debugging dashboard rather than an executive summary.
- **Root Cause**: Collapsed claim card exposed raw numeric tables and temporal rows.
- **Change Implemented**: Redesigned `ClaimRow.jsx` to follow strict hierarchy (Claim → Verdict → Confidence → One-line Reason → Key Evidence → Key Checks), moving deep diagnostics behind a "View detailed audit" accordion. Added Trust Score breakdown popover in `ResultsPage.jsx`.
- **Result**: Clean 5-second executive summary with full auditability available on click.

---

## Iteration 15 — Audit History Archive & State Fix
- **Problem Observed**: Visiting `/history` caused `listReports()` to mirror stripped 0-claim summary objects into backend memory, causing subsequent `/results/:id` views to display 0 claims.
- **Evidence / Measurement**: Opening History and then clicking a report card showed "No claims found".
- **Root Cause**: `listReports()` in `reportStore.js` called `mirrorReport(normalized)` on items where `claims` had been removed for list performance.
- **Change Implemented**: Prevented `listReports()` from overwriting full claim objects in `memoryReports`, updated `getReport()` to fall back to MongoDB when memory cache is incomplete, and made `Report.js` schema flexible for claims arrays.
- **Result**: History archive and Results pages communicate seamlessly without data loss.

---

## Iteration 16 — Final Submission Packaging & Brand Alignment
- **Problem Observed**: Stale branding ("ClaimForge"), leftover scratch files, and sidebar check counter clutter.
- **Evidence / Measurement**: Sidebar footer displayed mock counter `1 check stored` and `Hackathon Edition`.
- **Root Cause**: Accumulated hackathon development artifacts.
- **Change Implemented**: Cleaned repository root and `docs/`, deleted `scratch/` scratch files, updated user-facing branding to **ClaimForge**, removed sidebar footer clutter, updated `README.md` with verified metrics and GitHub-compatible screenshot links.
- **Result**: Clean, submission-ready repository structure.
