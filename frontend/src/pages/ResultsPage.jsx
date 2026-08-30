import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Download, ArrowLeft, ShieldCheck, Database, FileCheck,
  AlertTriangle, ChevronDown, ChevronUp, CheckCircle2,
  XCircle, HelpCircle, Upload, Inbox
} from 'lucide-react';
import MetricCard from '../components/MetricCard';
import TrustScoreRing from '../components/TrustScoreRing';
import ClaimRow from '../components/ClaimRow';
import { downloadJSON } from '../utils/export';
import { getReport, getAllReports } from '../api/client';

// ── helpers ────────────────────────────────────────────────────────────────

function formatDate(isoString) {
  if (!isoString) return 'Recent';
  return new Date(isoString).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric'
  });
}

// ── Trust Score Breakdown ──────────────────────────────────────────────────

function TrustScorePanel({ score, summary }) {
  const [open, setOpen] = useState(false);
  const s = summary || {};
  const verified = s.verified || 0;
  const inaccurate = s.inaccurate || 0;
  const falseCt = s.false || 0;
  const insufficient = s.insufficient || 0;
  const total = s.total || (verified + inaccurate + falseCt + insufficient) || 1;

  const numerator = (verified * 1.0 + inaccurate * 0.5 + insufficient * 0.25);
  const formulaScore = total > 0 ? Math.round((numerator / total) * 100) : 0;

  return (
    <div className="flex flex-col items-center gap-1">
      <div className="flex items-center gap-1">
        <TrustScoreRing score={score} />
        <button
          onClick={() => setOpen(!open)}
          className="text-[10px] text-[#178BFF] font-medium hover:underline flex items-center gap-0.5"
          title="Why this score?"
        >
          Why? {open ? <ChevronUp size={10} /> : <ChevronDown size={10} />}
        </button>
      </div>
      {open && (
        <div className="absolute z-20 mt-1 w-72 bg-white dark:bg-[#1E1E1E] border border-black/10 dark:border-white/10 rounded-xl shadow-xl p-4 text-xs flex flex-col gap-3"
          style={{ top: '100%', left: '50%', transform: 'translateX(-50%)' }}>
          <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] text-sm">Trust Score Breakdown</p>
          <div className="flex flex-col gap-1.5">
            {[
              { label: 'Verified', count: verified, weight: '1.0', color: 'text-[#3B6D11]' },
              { label: 'Inaccurate', count: inaccurate, weight: '0.5', color: 'text-[#854F0B]' },
              { label: 'Insufficient Evidence', count: insufficient, weight: '0.25', color: 'text-[#6B6B6B]' },
              { label: 'False', count: falseCt, weight: '0.0', color: 'text-[#A32D2D]' },
            ].map(({ label, count, weight, color }) => (
              <div key={label} className="flex items-center justify-between">
                <span className={`${color} font-medium`}>{label}: {count}</span>
                <span className="text-[#9A9A9A]">× {weight}</span>
              </div>
            ))}
          </div>
          <div className="pt-2 border-t border-black/5 dark:border-white/5 text-[#6B6B6B] dark:text-[#9A9A9A]">
            <p>Formula:</p>
            <p className="font-mono text-[10px] break-all">
              ({verified}×1.0 + {inaccurate}×0.5 + {insufficient}×0.25) / {total} = <span className="font-bold text-[#1A1A1A] dark:text-[#F0F0F0]">{formulaScore}%</span>
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Tab Button ──────────────────────────────────────────────────────────────

function Tab({ label, count, value, active, onClick }) {
  return (
    <button
      onClick={() => onClick(value)}
      className={`px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
        active
          ? 'bg-[#EBEBEB] dark:bg-[#252525] text-[#1A1A1A] dark:text-[#F0F0F0]'
          : 'text-[#6B6B6B] dark:text-[#9A9A9A] hover:bg-[#F5F5F3] dark:hover:bg-[#1A1A1A]'
      }`}
    >
      {label} ({count})
    </button>
  );
}

// ── Main Page ───────────────────────────────────────────────────────────────

export default function ResultsPage() {
  const { reportId } = useParams();
  const navigate = useNavigate();
  const [filter, setFilter] = useState('ALL');
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchReportData = async () => {
      try {
        setLoading(true);
        setError(null);

        let targetId = reportId;

        // If no specific reportId is passed or it is 'latest', find the most recent report
        if (!targetId || targetId === 'latest') {
          const reports = await getAllReports();
          if (Array.isArray(reports) && reports.length > 0) {
            targetId = reports[0].id;
          } else {
            setReport(null);
            setLoading(false);
            return;
          }
        }

        const data = await getReport(targetId);
        setReport(data);
      } catch (err) {
        console.error('Error fetching report:', err);
        setError('Failed to load report');
      } finally {
        setLoading(false);
      }
    };

    fetchReportData();
  }, [reportId]);

  if (loading) {
    return (
      <div className="p-6 max-w-5xl mx-auto flex flex-col gap-8 w-full mt-2 animate-pulse">
        <div className="flex justify-between items-center">
          <div className="flex flex-col gap-2">
            <div className="h-6 w-48 bg-black/10 dark:bg-white/10 rounded-md" />
            <div className="h-4 w-32 bg-black/10 dark:bg-white/10 rounded-md" />
          </div>
          <div className="flex gap-3">
            <div className="h-9 w-24 bg-black/10 dark:bg-white/10 rounded-lg" />
            <div className="h-9 w-32 bg-black/10 dark:bg-white/10 rounded-lg" />
          </div>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          {[1,2,3,4,5].map(i => (
            <div key={i} className="h-24 bg-black/10 dark:bg-white/10 rounded-xl" />
          ))}
        </div>
        <div className="flex flex-col gap-4 mt-4">
          <div className="h-4 w-24 bg-black/10 dark:bg-white/10 rounded-md mb-2" />
          {[1,2,3].map(i => (
            <div key={i} className="h-32 bg-black/10 dark:bg-white/10 rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  // Clean empty state when no reports exist at all
  if (!report && !error) {
    return (
      <div className="p-6 max-w-3xl mx-auto flex flex-col items-center justify-center gap-5 w-full mt-16 text-center">
        <div className="w-16 h-16 rounded-full bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center">
          <Inbox size={32} />
        </div>
        <div>
          <h2 className="text-xl font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">No Audit Results Yet</h2>
          <p className="text-sm text-[#6B6B6B] dark:text-[#9A9A9A] max-w-md mt-1">
            Upload a PDF document to run claim intelligence, live evidence research, and generate your first verification report.
          </p>
        </div>
        <button
          onClick={() => navigate('/')}
          className="flex items-center gap-2 px-6 py-2.5 bg-[#178BFF] hover:bg-[#0F7AE8] text-white text-sm font-medium rounded-lg transition-colors mt-2"
        >
          <Upload size={16} />
          Upload PDF Document
        </button>
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="p-6 max-w-3xl mx-auto flex flex-col items-center justify-center gap-6 w-full mt-20 text-center">
        <div className="w-16 h-16 rounded-full bg-[#FCEBEB] dark:bg-[#A32D2D]/20 flex items-center justify-center mb-2">
          <span className="text-2xl">📄</span>
        </div>
        <h2 className="text-2xl font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">Report Not Found</h2>
        <p className="text-[#6B6B6B] dark:text-[#9A9A9A] max-w-md">
          The report you are looking for does not exist or may have been deleted.
        </p>
        <div className="flex gap-4 mt-4">
          <button onClick={() => navigate('/')}
            className="px-6 py-2.5 bg-[#178BFF] hover:bg-[#0F7AE8] text-white text-sm font-medium rounded-lg transition-colors">
            Go to Upload
          </button>
          <button onClick={() => navigate('/history')}
            className="px-6 py-2.5 border border-black/10 dark:border-white/10 text-sm font-medium rounded-lg text-[#1A1A1A] dark:text-[#F0F0F0] hover:bg-[#F5F5F3] dark:hover:bg-[#1A1A1A] transition-colors">
            View History
          </button>
        </div>
      </div>
    );
  }

  const claimsList = report.claims || [];
  const filteredClaims = claimsList.filter(c => filter === 'ALL' || c.status === filter);
  const insufficientCount = report.summary?.insufficient
    ?? claimsList.filter(c => c.status === 'INSUFFICIENT_EVIDENCE').length;

  // Evidence Sources & Primary Sources counts
  const totalEvidenceRecords = claimsList.reduce(
    (sum, c) => sum + (Array.isArray(c.evidence) ? c.evidence.length : 0),
    0
  );

  const primarySourcesCount = claimsList.reduce(
    (sum, c) => sum + (
      Array.isArray(c.evidence)
        ? c.evidence.filter(e => e && (e.primary_source === true || e.source_tier === 1)).length
        : 0
    ),
    0
  );

  const falseAndInaccurate = (report.summary?.false || 0) + (report.summary?.inaccurate || 0);

  return (
    <div className="p-6 max-w-5xl mx-auto flex flex-col gap-8 w-full mt-2">

      {/* ── EXECUTIVE HEADER ─────────────────────────────────────── */}
      <div className="flex items-center justify-between flex-wrap gap-4 border-b border-black/10 dark:border-white/10 pb-6">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#178BFF]">
            Executive Verification Report
          </span>
          <h1 className="text-2xl font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mt-1">
            {report.filename}
          </h1>
          <p className="text-sm text-[#6B6B6B] dark:text-[#9A9A9A]">
            Analyzed on {formatDate(report.createdAt)}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => downloadJSON(report, `report-${report.id}`)}
            className="flex items-center gap-2 px-4 py-2 border border-black/10 dark:border-white/10 text-sm font-medium rounded-lg text-[#1A1A1A] dark:text-[#F0F0F0] hover:bg-[#F5F5F3] dark:hover:bg-[#1A1A1A] transition-colors"
          >
            <Download size={16} />
            Export JSON
          </button>
          <button
            onClick={() => navigate('/')}
            className="flex items-center gap-2 px-4 py-2 bg-[#178BFF] hover:bg-[#0F7AE8] text-white text-sm font-medium rounded-lg transition-colors"
          >
            <ArrowLeft size={16} />
            Check another PDF
          </button>
        </div>
      </div>

      {/* ── SUMMARY METRICS ──────────────────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {/* Trust Score with breakdown */}
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex flex-col items-center gap-1 relative">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9A9A9A] mb-1">Trust Score</p>
          <TrustScorePanel score={report.trustScore} summary={report.summary} />
        </div>

        {/* Evidence Sources */}
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex flex-col items-center justify-center gap-0.5 text-center">
          <Database size={18} className="text-[#178BFF] mb-1" />
          <p className="text-2xl font-bold text-[#1A1A1A] dark:text-[#F0F0F0]">{totalEvidenceRecords}</p>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Evidence Sources</p>
          {primarySourcesCount > 0 && (
            <p className="text-[9px] text-[#3B6D11] dark:text-[#8DD44B] font-medium">
              {primarySourcesCount} primary
            </p>
          )}
        </div>

        {/* Verified */}
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex flex-col items-center justify-center gap-0.5 text-center">
          <CheckCircle2 size={18} className="text-[#3B6D11] mb-1" />
          <p className="text-2xl font-bold text-[#3B6D11]">{report.summary?.verified ?? 0}</p>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Verified</p>
        </div>

        {/* False / Inaccurate */}
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex flex-col items-center justify-center gap-0.5 text-center">
          <XCircle size={18} className="text-[#A32D2D] mb-1" />
          <p className="text-2xl font-bold text-[#A32D2D]">{falseAndInaccurate}</p>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9A9A9A]">False / Inaccurate</p>
        </div>

        {/* Needs More Evidence */}
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex flex-col items-center justify-center gap-0.5 text-center">
          <HelpCircle size={18} className="text-[#854F0B] mb-1" />
          <p className="text-2xl font-bold text-[#854F0B]">{insufficientCount}</p>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Needs More Evidence</p>
        </div>
      </div>

      {/* ── CLAIMS SECTION ────────────────────────────────────────── */}
      <div className="flex flex-col gap-6">

        {/* Filter Tabs */}
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9A9A9A] mb-3">
            Fact-Checking Investigation Results
          </p>
          <div className="flex items-center gap-2 border-b border-black/10 dark:border-white/10 pb-3 overflow-x-auto">
            <Tab label="All" count={report.summary?.total ?? claimsList.length} value="ALL" active={filter === 'ALL'} onClick={setFilter} />
            <Tab label="Verified" count={report.summary?.verified ?? 0} value="VERIFIED" active={filter === 'VERIFIED'} onClick={setFilter} />
            <Tab label="Inaccurate" count={report.summary?.inaccurate ?? 0} value="INACCURATE" active={filter === 'INACCURATE'} onClick={setFilter} />
            <Tab label="False" count={report.summary?.false ?? 0} value="FALSE" active={filter === 'FALSE'} onClick={setFilter} />
            <Tab label="Insufficient" count={insufficientCount} value="INSUFFICIENT_EVIDENCE" active={filter === 'INSUFFICIENT_EVIDENCE'} onClick={setFilter} />
          </div>
        </div>

        {/* Claims List */}
        <div className="flex flex-col gap-4">
          {filteredClaims.length > 0 ? (
            filteredClaims.map(claim => (
              <ClaimRow key={claim.id || claim.claim_id} claim={claim} />
            ))
          ) : (
            <div className="py-8 text-center text-[#6B6B6B] dark:text-[#9A9A9A] text-sm">
              {report.summary?.total === 0 && filter === 'ALL'
                ? 'No claims found. If your document contains factual claims, check your API dashboard.'
                : 'No claims found for this filter.'}
            </div>
          )}
        </div>

        {/* Why Trust This Report */}
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-6 flex flex-col gap-4 mt-4">
          <div className="flex items-center gap-2 border-b border-black/5 dark:border-white/5 pb-3">
            <ShieldCheck size={20} className="text-[#3B6D11]" />
            <h3 className="text-base font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">
              Why Trust This Report?
            </h3>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs text-[#6B6B6B] dark:text-[#9A9A9A]">
            <div className="flex flex-col gap-1 bg-[#F9F9F8] dark:bg-[#202020] p-3 rounded-lg border border-black/5 dark:border-white/5">
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">Independent Research</p>
              <p className="leading-relaxed">Every claim is independently researched across live web sources and primary filings.</p>
            </div>
            <div className="flex flex-col gap-1 bg-[#F9F9F8] dark:bg-[#202020] p-3 rounded-lg border border-black/5 dark:border-white/5">
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">Primary Source Priority</p>
              <p className="leading-relaxed">Official SEC filings, government datasets, and primary press releases take precedence over syndicated blogs.</p>
            </div>
            <div className="flex flex-col gap-1 bg-[#F9F9F8] dark:bg-[#202020] p-3 rounded-lg border border-black/5 dark:border-white/5">
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">Non-Majority Voting &amp; Auditability</p>
              <p className="leading-relaxed">Reconciles 17 conflict dimensions without majority voting and preserves explicit evidence citations.</p>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
