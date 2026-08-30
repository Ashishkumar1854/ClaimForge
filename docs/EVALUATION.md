# ClaimForge Phase 12 — Evaluation & Benchmark Status

This document records the evaluation framework, ground truth dataset structure, and status of live benchmark execution.

## Evaluation Methodology & Dataset

The evaluation framework uses a frozen benchmark dataset (`evaluation/cases/manifest.json` and `evaluation/ground_truth/manifest.json`) covering 7 core claim archetypes:

1. **Numerical Claim** (NVIDIA FY2024 Revenue)
2. **Numerical Contradiction Claim** (Apple FY2023 Revenue)
3. **Date-Sensitive Outdated Claim** (Twitter 140 Character Limit)
4. **Compound Claim** (GPT-4 vs GPT-4o Release Dates)
5. **Date-Sensitive Launch Claim** (Microsoft 365 Copilot Launch)
6. **Future Forecast Claim** (AI Search 80% Market Share by 2027)
7. **Ambiguous Marketing Claim** (Best-in-Class Enterprise AI)

Ground truth relies on a primary-source-first rubric (SEC Form 10-K filings, official newsroom announcements, product policy posts).

---

## Live Benchmark Evaluation Status

> [!WARNING]
> **Status: UNVERIFIED / PENDING LIVE RUN**
> Live benchmark result artifacts (`evaluation/results/baseline.json` and `evaluation/results/claimforge.json`) were **NOT** generated because live execution against the AI service was blocked by OpenAI API quota exhaustion in the test environment.
>
> In accordance with project evaluation integrity guidelines, live accuracy percentages (e.g. baseline vs ClaimForge accuracy) are marked **UNVERIFIED** and not claimed as empirical results until a complete live run writes the output artifacts to `evaluation/results/`.

---

## Verified Deterministic Test Coverage

While live LLM search evaluation remains pending API quota reset:
- **151 unit tests** across 8 test modules (`ai-service/tests`) execute 100% deterministically in **1.11 seconds**.
- **0 network or LLM calls** are required to verify the 11-phase intelligence pipeline rules.

### Pipeline Test Modules:
1. `test_claim_intelligence.py` (10 tests)
2. `test_research_planner.py` (13 tests)
3. `test_evidence_researcher.py` (19 tests)
4. `test_evidence_ranking.py` (7 tests)
5. `test_adversarial_analysis.py` (8 tests)
6. `test_numerical_temporal.py` (34 tests)
7. `test_contradiction_resolver.py` (25 tests)
8. `test_final_judge.py` (35 tests)

---

## How To Run Live Evaluation (When API Credits Available)

1. Start the AI service with a valid `OPENAI_API_KEY`:
   ```bash
   cd ai-service
   uvicorn app.main:app --reload --port 8000
   ```
2. Execute the evaluator:
   ```bash
   python evaluation/evaluator.py --ai-service-url http://localhost:8000
   ```
3. Verify that `evaluation/results/baseline.json` is generated before recording live metrics.
