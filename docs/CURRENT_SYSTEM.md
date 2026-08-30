# ClaimForge Current System Baseline

This document captures the current implementation as found in the local repository at the start of the upgrade work.

## Repository Shape

- `frontend/` React + Vite + Tailwind UI
- `backend/` Node.js + Express API
- `ai-service/` Python + FastAPI analysis service
- `docs/` project direction and implementation notes

## Current End-to-End Flow

```text
User
  ↓
Frontend (React/Vite)
  ↓
Node Backend (Express)
  ↓
Python AI Service (FastAPI)
  ↓
PDF text extraction (PyMuPDF)
  ↓
Claim Intelligence layer
  ↓
Structured claim extraction and atomic decomposition
  ↓
Research Planner
  ↓
Structured research plan per claim
  ↓
Evidence Researcher
  ↓
Structured evidence collection
  ↓
Evidence Ranking
  ↓
Deterministic source-quality scoring and grouping
  ↓
Adversarial Evidence Analysis
  ↓
Numerical & Temporal Verification (Deterministic)
  ↓
Contradiction Resolution (Deterministic)
  ↓
Final Verification Judge (Phase 11 - Deterministic)
  ↓
MongoDB report persistence
  ↓
Frontend results/history views
```

## Frontend

### Entry points

- `frontend/src/main.jsx` mounts the React app.
- `frontend/src/App.jsx` defines routes and the layout shell.

### Routes

- `/` -> upload page
- `/processing/:reportId` -> live progress page
- `/results/:reportId` -> final report page
- `/history` -> previous reports page

### UI flow

- `UploadPage` accepts a single PDF up to 20 MB.
- On upload, the frontend posts the file to the backend and navigates to the processing page with filename and size in router state.
- `useReportStatus` polls the backend every 2 seconds.
- `ProcessingPage` maps backend step names to a progress bar and step list.
- `ResultsPage` fetches the final report and renders trust score, summary counts, and claim rows.
- `HistoryPage` loads all reports and allows deletion.

### Frontend API base URL

- `frontend/src/api/client.js` uses `VITE_API_URL`, defaulting to `http://localhost:3001`.

## Backend

### Startup

- `backend/src/server.js`
- Express app with `cors`, `express.json()`, and `mongoose.connect(MONGODB_URI)`
- Creates `uploads/` if missing
- Mounts routes under `/api`

### Routes

- `POST /api/upload`
- `GET /api/ping`
- `GET /api/report/:id`
- `GET /api/report/:id/status`
- `POST /api/report/:id/status`
- `GET /api/reports`
- `DELETE /api/report/:id`

### Upload flow

- `backend/src/controllers/uploadController.js` receives the PDF through `multer`
- The file is stored on disk in `backend/uploads/`
- A `Report` document is created with:
  - `filename`
  - `fileSize`
  - `status = processing`
  - `currentStep = parsing`
  - `searchProgress = { done: 0, total: 0 }`
- The backend calls `aiConnector.analyzeInBackground(reportId, filePath)` without awaiting it
- The client receives `202` with `{ reportId }`

### AI connector

- `backend/src/services/aiConnector.js`
- Reads the PDF from disk
- Converts the file to base64
- POSTs to `AI_SERVICE_URL/analyze`
- Sends:
  - `fileData`
  - `reportId`
  - `callback_url`

### Backend report model

File: `backend/src/models/Report.js`

Stored fields include:

- `filename`
- `fileSize`
- `status`: `processing | complete | error`
- `currentStep`: `parsing | extracting | searching | verifying | building`
- `searchProgress`
- `trustScore`
- `summary`
- `claims[]`
- `createdAt`

### Report API behavior

- `GET /api/report/:id` returns the report, adds `id`, removes `_id` and `__v`
- `GET /api/report/:id/status` returns current step, status, and progress
- `POST /api/report/:id/status` updates current step and optional progress
- `GET /api/reports` returns report history without claims
- `DELETE /api/report/:id` deletes a report

## AI Service

### Startup

- `ai-service/app/main.py`
- FastAPI app
- CORS allows all origins
- `GET /health` returns `{ "status": "ok" }`

### Request route

- `POST /analyze` in `ai-service/app/routes/analyze.py`

### Analysis flow

1. Receives base64 PDF payload.
2. Decodes PDF bytes.
3. Extracts text with PyMuPDF.
4. Extracts claims with OpenAI.
5. For each claim:
   - sleeps 4 seconds
   - searches Tavily
   - ranks the collected evidence deterministically
   - verifies using OpenAI
6. Returns `{ claims: [...] }`
7. Posts progress updates back to the backend callback URL.

### PDF extraction

File: `ai-service/app/services/pdf_extractor.py`

- Opens the PDF from bytes using `fitz.open(stream=..., filetype="pdf")`
- Concatenates text from all pages
- On failure, prints an error and returns `""`

### Claim extraction

Files:

- `ai-service/app/services/claim_intelligence.py`
- `ai-service/app/services/claim_extractor.py`

- Produces structured claim objects with:
  - `claim_id`
  - `claim`
  - `type`
  - `importance`
  - `entities`
  - `numbers`
  - `dates`
  - `geography`
  - `context`
  - `atomic_claims`
  - `verification_requirements`
- Each claim can also carry a `research_plan` object that captures the Phase 5 research strategy.
- Uses deterministic extraction and decomposition by default.
- Optional LLM enrichment exists behind the `CLAIM_INTELLIGENCE_USE_LLM=1` flag.
- Document text is treated as untrusted data, not instructions.
- Backward compatibility is preserved by keeping the `claim` field for the existing verifier.

### Research planning

File: `ai-service/app/services/research_planner.py`

- Consumes the structured Phase 4 claim object.
- Produces a structured `research_plan` with:
  - `research_goal`
  - `priority`
  - `requires_primary_source`
  - `requires_recent_evidence`
  - `requires_counter_evidence`
  - `tasks[]`
- Tasks are generated deterministically from the claim type, importance, numbers, dates, geography, and compound atomic claims.
- Query text is sanitized so document-supplied instruction-like content cannot steer the planner.
- The AI service attaches the plan to each claim before the existing verifier runs.

### Evidence research

File: `ai-service/app/services/evidence_researcher.py`

- Consumes the structured `research_plan` for each claim.
- Executes task-driven searches using the shared Tavily search helper.
- Normalizes and deduplicates result URLs.
- Fetches source content where practical and stores a structured `evidence[]` array.
- Preserves traceability from claim -> atomic claim -> research task -> evidence record.
- Records task-level execution metadata so failures do not crash the entire claim.
- The verifier can reuse collected evidence instead of issuing a second search when evidence is available.

### Evidence ranking

File: `ai-service/app/services/evidence_ranking.py`

- Consumes the structured `evidence[]` array produced by the research phase.
- Scores each source across authority, relevance, directness, primary-source signal, independence, freshness, and completeness.
- Groups obvious duplicates and syndicated copies without deleting the underlying evidence records.
- Produces an explainable `evidence_ranking` object that is stored with each claim.
- Does not produce VERIFIED / FALSE / INACCURATE verdicts.
- The verifier still receives the raw evidence pool so the phase boundary remains intact.

### Adversarial evidence analysis

File: `ai-service/app/services/adversarial_analysis.py`

- Consumes the Phase 4 atomic claim structure, Phase 6 evidence records, and Phase 7 evidence ranking output.
- Separates evidence into supporting, challenging, and neutral relations for each claim fragment.
- Detects support-vs-challenge balance signals, source-dependence concerns, numeric disagreements, date mismatches, geography mismatches, ranking conflicts, and stale evidence for current-state claims.
- Produces a structured `evidence_analysis` object with:
  - `supporting_evidence`
  - `challenging_evidence`
  - `neutral_evidence`
  - `evidence_balance`
  - `atomic_claims`
  - `additional_research_needed`
  - `analysis_reasons`
  - `stats`
- Does not emit final verdicts, confidence scores, trust scores, or final judges.
- Is designed to inform later verification and review steps without replacing them.

### Verification

File: `ai-service/app/services/verifier.py`

- Uses Tavily search first
- `search_depth="basic"`
- `max_results=3`
- Builds evidence text from search results
- Loads `app/prompts/verify_claim.txt`
- Calls OpenAI `gpt-4o-mini` with `response_format={"type":"json_object"}`
- On Tavily failure or OpenAI failure, returns a fallback false-like response

### Claim intelligence output in reports

- The AI service now returns richer claim metadata along with verification output.
- The AI service now also returns a structured research plan for each claim.
- The AI service now also returns structured evidence records and task execution metadata.
- The AI service now also returns evidence ranking metadata for each claim.
- The AI service now also returns adversarial evidence analysis metadata for each claim.
- The backend stores that metadata in the report claims array when persistence allows it.
- Existing frontend views continue to rely on the legacy `claim`, `status`, `confidence`, and `sources` fields.

### LLM provider and key handling

File: `ai-service/app/services/openai_client.py`

- Current provider: OpenAI
- Supports:
  - `OPENAI_API_KEY_1` through `OPENAI_API_KEY_9`
  - `OPENAI_API_KEY`
- Tries keys in order until one succeeds
- If all fail, raises the last exception

### Current AI-service env usage

- `OPENAI_API_KEY_*`
- `TAVILY_API_KEY`

## Current Verdict Logic

Current verdicts stored and displayed:

- `VERIFIED`
- `INACCURATE`
- `FALSE`

Current trust score formula in backend:

```text
trustScore = round(((verified + inaccurate * 0.5) / total) * 100)
```

If no claims are present, trust score remains `0`.

## Current UI Presentation Layer

### Status Badges
- **VERIFIED**: Green badge with check dot (`VERIFIED`).
- **INACCURATE**: Amber badge with alert dot (`INACCURATE`).
- **FALSE**: Red badge with error dot (`FALSE`).
- **INSUFFICIENT_EVIDENCE**: Neutral gray badge (`INSUFFICIENT EVIDENCE`).

### Upload Page (`UploadPage.jsx`)
- Framed as "Verify what your document claims".
- Highlights the 4 pipeline stages: Claim Intelligence, Evidence Research, Adversarial Verification, Final Judgment.

### Processing Page (`ProcessingPage.jsx`)
- Framed as an Investigation Pipeline status display.
- Real-time step progress (`parsing`, `extracting`, `searching`, `verifying`, `building`).

### Results Page (`ResultsPage.jsx`)
- Executive Verification Report header with document title & date.
- 5 Summary Metric Cards (Trust Score Ring, Verified, Inaccurate, False, Insufficient Evidence).
- Evidence & Audit Overview Bar (total evidence records, primary sources, contradiction conflicts, numeric checks).
- 5 Filter Tabs (`All`, `Verified`, `Inaccurate`, `False`, `Insufficient`).
- "Why Trust This Report?" transparency card detailing factual auditing capabilities.

### Claim Row Component (`ClaimRow.jsx`)
- Verdict badge, confidence bar, claim text, short explanation.
- Fact correction alert box for inaccurate/false claims.
- Unresolved conflict warning alert for clashing independent sources.
- Numeric comparison card (Claimed vs Evidence vs Diff %).
- Temporal comparison card (Claim period vs Evidence period).
- Expandable **"Why this verdict?"** Investigation Audit drawer with pipeline visual, decision reasons, supporting vs challenging evidence balance, and compound atomic sub-claims breakdown.

### History page

- Shows report filename, date, claim count, and trust score
- Deletion is supported

## Current Limitations

- The backend currently depends on MongoDB Atlas SRV DNS resolution and fails if the local machine/network cannot resolve the cluster host.
- The current system is still a binary-ish fact-checking flow, not the richer evidence-auditor model described in `docs/discussion.md` and `docs/implementation.md`.
- The AI service is still a single-pass claim extractor + Tavily search + OpenAI verifier.
- Claim extraction and verification are both driven by prompts, not a multi-agent reasoning stack.
- Progress handling is simple and backend-driven.
- The AI service sleeps 4 seconds per claim, which slows analysis noticeably.
- No dedicated source ranking, contradiction detection, or freshness calibration exists yet.
- Errors are often swallowed into generic fallback values instead of structured failure reasons.

## Known Bugs / Mismatches

- `README.md` still describes an older Gemini-based setup, but the current AI code uses OpenAI keys and `gpt-4o-mini`.
- The backend startup currently fails on:
  - `querySrv ENOTFOUND _mongodb._tcp.cluster0.lwjgwek.mongodb.net`
- This means a full local end-to-end run is blocked until the Atlas DNS/network issue is resolved.
- The app currently still exposes only `VERIFIED`, `INACCURATE`, and `FALSE`, which does not match the new target verdict taxonomy in the phase docs.

## Existing Tests

- `backend/package.json` has a placeholder `npm test` script that exits with an error.
- No repo-level application tests were found for the frontend/backend/AI service flows.
- The AI service and frontend dependencies include vendor/library test files under `node_modules` and the Python virtual environment, but these are not project tests.

## Exact Local Commands Used

### Dependency install

```bash
cd /Users/ashishkumar/Projects/ClaimForge/claimforge/backend
npm install

cd /Users/ashishkumar/Projects/ClaimForge/claimforge/frontend
npm install

cd /Users/ashishkumar/Projects/ClaimForge/claimforge/ai-service
pip install fastapi uvicorn pymupdf requests openai python-multipart python-dotenv tavily-python
```

### Local run attempts

```bash
cd /Users/ashishkumar/Projects/ClaimForge/claimforge/backend
npm run dev
```

```bash
cd /Users/ashishkumar/Projects/ClaimForge/claimforge/frontend
npm run dev
```

```bash
cd /Users/ashishkumar/Projects/ClaimForge/claimforge/ai-service
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Observed result

- Frontend and AI service were started during local checks.
- Backend failed to complete startup because MongoDB Atlas SRV DNS resolution failed.
- The reported error was:

```text
querySrv ENOTFOUND _mongodb._tcp.cluster0.lwjgwek.mongodb.net
```

## Summary

The current repository is a single-pass PDF fact-checking system:

`PDF upload -> file save -> backend report creation -> AI service text extraction -> OpenAI claim extraction -> Tavily search -> OpenAI verification -> MongoDB report write -> frontend status/results UI`

This baseline is now documented and can be used for Phase 2 stabilization work.
