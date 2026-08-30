import { useState } from 'react';
import {
  Globe, AlertTriangle, ChevronDown, ChevronUp,
  AlertCircle, CheckCircle2, XCircle, ShieldCheck,
  Calendar, Hash, Database, ExternalLink, BookOpen
} from 'lucide-react';
import StatusBadge from './StatusBadge';
import ConfidenceBar from './ConfidenceBar';

// ── helpers ──────────────────────────────────────────────────────────────────

function sourceLabel(bucket) {
  const map = {
    regulatory_filing: 'Regulatory Filing',
    government_source: 'Government',
    official_company_source: 'Official Source',
    original_research: 'Research',
    authoritative_database: 'Database',
    reputable_news: 'News',
    industry_publication: 'Industry',
    blog: 'Blog',
    social_media: 'Social',
  };
  return map[bucket] || 'Web Source';
}

function sourceTierColor(tier) {
  if (tier === 1) return 'bg-[#EAF3DE] text-[#3B6D11] dark:bg-[#3B6D11]/20 dark:text-[#8DD44B]';
  if (tier === 2) return 'bg-[#EFF6FF] text-[#1D4ED8] dark:bg-[#1D4ED8]/20 dark:text-[#93C5FD]';
  return 'bg-[#F5F5F3] text-[#6B6B6B] dark:bg-[#252525] dark:text-[#9A9A9A]';
}

function summariseTemporalFindings(tempFindings) {
  if (!Array.isArray(tempFindings) || tempFindings.length === 0) return null;
  const bad = tempFindings.filter(f =>
    f.finding && !['exact_period_match','exact_quarter_match','compatible_period',
      'current_state_supported','forecast_match'].includes(f.finding)
  );
  const unknown = tempFindings.filter(f => f.finding === 'temporal_context_unknown');
  if (bad.length === 0 && unknown.length === 0) {
    return { ok: true, label: 'Period compatible' };
  }
  if (unknown.length === tempFindings.length) {
    return { ok: null, label: 'Period could not be established' };
  }
  return { ok: false, label: `${bad.length} temporal mismatch${bad.length !== 1 ? 'es' : ''} found` };
}

function summariseNumericFindings(numFindings) {
  if (!Array.isArray(numFindings) || numFindings.length === 0) return null;
  const insufficient = numFindings.filter(f => f.finding === 'insufficient_numeric_data');
  const matches = numFindings.filter(f => ['exact_match','rounding_difference','approximate_match','compatible_with_rounding'].includes(f.finding));
  const mismatches = numFindings.filter(f => ['numeric_conflict','currency_mismatch','percentage_mismatch','unit_mismatch'].includes(f.finding));
  if (numFindings.length === insufficient.length) {
    return { ok: null, label: 'No comparable value found' };
  }
  if (mismatches.length > 0) {
    return { ok: false, label: `${mismatches.length} material mismatch${mismatches.length !== 1 ? 'es' : ''} found` };
  }
  return { ok: true, label: `${matches.length} relevant value${matches.length !== 1 ? 's' : ''} matched` };
}

function CheckRow({ icon: Icon, label, status }) {
  // status: true = ✓, false = ✗, null = ℹ
  const color = status === true
    ? 'text-[#3B6D11] dark:text-[#8DD44B]'
    : status === false
    ? 'text-[#A32D2D] dark:text-[#FCEBEB]'
    : 'text-[#6B6B6B] dark:text-[#9A9A9A]';
  const mark = status === true ? '✓' : status === false ? '✗' : 'ℹ';
  return (
    <div className={`flex items-center gap-1.5 text-[11px] font-medium ${color}`}>
      <span>{mark}</span>
      <span>{label}</span>
    </div>
  );
}

// ── main component ────────────────────────────────────────────────────────────

export default function ClaimRow({ claim }) {
  const [expanded, setExpanded] = useState(false);

  const fj = claim.final_judgment || {};
  const reasons = fj.decision_reasons || (claim.explanation ? [claim.explanation] : []);
  const atomicList = claim.atomic_claims || fj.atomic_judgments || [];

  // Numerical & Temporal
  const numTempObj = claim.numerical_temporal_verification || {};
  const numFindings = Array.isArray(numTempObj.numeric_findings) ? numTempObj.numeric_findings : [];
  const tempFindings = Array.isArray(numTempObj.temporal_findings) ? numTempObj.temporal_findings : [];

  // Contradiction
  const contradictionObj = claim.contradiction_resolution || {};
  const conflictGroups = Array.isArray(contradictionObj.conflict_groups) ? contradictionObj.conflict_groups : [];
  const unresolvedList = Array.isArray(contradictionObj.unresolved_conflicts) ? contradictionObj.unresolved_conflicts : [];

  // Adversarial
  const adversarialObj = claim.evidence_analysis || {};
  const supportingEv = Array.isArray(adversarialObj.supporting_evidence) ? adversarialObj.supporting_evidence : [];
  const challengingEv = Array.isArray(adversarialObj.challenging_evidence) ? adversarialObj.challenging_evidence : [];

  // Evidence pool
  const rawEvidencePool = Array.isArray(claim.evidence) ? claim.evidence : [];

  // Best evidence — tier 1 first, then tier 2, limited to 3
  const sortedEvidence = [...rawEvidencePool].sort((a, b) => {
    const ta = a.source_tier ?? 9;
    const tb = b.source_tier ?? 9;
    if (ta !== tb) return ta - tb;
    return (b.overall_score || 0) - (a.overall_score || 0);
  });
  const keyEvidence = sortedEvidence.slice(0, 3);

  // Key checks summaries
  const tempSummary = summariseTemporalFindings(tempFindings);
  const numSummary = summariseNumericFindings(numFindings);
  const hasPrimarySource = rawEvidencePool.some(e => e && e.primary_source === true);
  const hasCorroboration = rawEvidencePool.filter(e => e && (e.independence === 'independent')).length >= 2;

  // Ranked evidence for detailed audit
  const rankedEntries = (claim.evidence_ranking?.evidence_rankings || []);

  return (
    <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl shadow-sm overflow-hidden">

      {/* ── COLLAPSED CARD ─────────────────────────────────────────── */}
      <div className="p-5 flex flex-col gap-3">

        {/* Type + Compound badges */}
        <div className="flex items-center gap-2 flex-wrap">
          {claim.type && (
            <span className="inline-block text-[10px] font-semibold uppercase tracking-wider text-[#6B6B6B] dark:text-[#9A9A9A] bg-[#F5F5F3] dark:bg-[#252525] px-2 py-0.5 rounded">
              {claim.type.replace(/_/g, ' ')}
            </span>
          )}
          {claim.is_compound && (
            <span className="inline-block text-[10px] font-semibold uppercase tracking-wider text-[#178BFF] bg-[#178BFF]/10 px-2 py-0.5 rounded">
              Compound · {atomicList.length} sub-claims
            </span>
          )}
        </div>

        {/* CLAIM TEXT */}
        <p className="text-[15px] font-medium text-[#1A1A1A] dark:text-[#F0F0F0] leading-snug">
          {claim.claim || claim.text}
        </p>

        {/* VERDICT + CONFIDENCE row */}
        <div className="flex items-center gap-4 flex-wrap">
          <StatusBadge status={claim.status} />
          <div className="flex items-center gap-2 flex-1 min-w-[140px] max-w-[220px]">
            <span className="text-xs text-[#9A9A9A] whitespace-nowrap">{claim.confidence}% confidence</span>
            <div className="flex-1">
              <ConfidenceBar confidence={claim.confidence} />
            </div>
          </div>
        </div>

        {/* ONE-LINE REASON */}
        {claim.explanation && (
          <p className="text-sm text-[#6B6B6B] dark:text-[#9A9A9A] leading-relaxed line-clamp-2">
            {claim.explanation}
          </p>
        )}

        {/* FACT CORRECTION */}
        {claim.actualFact && (
          <div className="flex items-start gap-2 bg-[#FAEEDA] dark:bg-[#854F0B]/20 p-3 rounded-lg text-sm text-[#854F0B] dark:text-[#F0C860] border border-[#854F0B]/20">
            <AlertTriangle size={15} className="shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">Fact correction: </span>
              <span>{claim.actualFact}</span>
            </div>
          </div>
        )}

        {/* UNRESOLVED CONFLICT */}
        {unresolvedList.length > 0 && (
          <div className="flex items-start gap-2 bg-[#FCEBEB] dark:bg-[#A32D2D]/20 p-3 rounded-lg text-sm text-[#A32D2D] dark:text-[#FCEBEB] border border-[#A32D2D]/20">
            <AlertCircle size={15} className="shrink-0 mt-0.5" />
            <span className="font-semibold">Evidence conflict: </span>
            <span>Independent credible sources disagree on this claim.</span>
          </div>
        )}

        {/* KEY EVIDENCE (top 3 sources) */}
        {keyEvidence.length > 0 && (
          <div className="flex flex-col gap-1.5">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Key Evidence</p>
            <div className="flex flex-col gap-1">
              {keyEvidence.map((ev, idx) => {
                const url = ev.url || ev.final_url;
                const name = ev.source_name || ev.title || 'Source';
                const bucket = ev.source_type_bucket || ev.source_type;
                const tier = ev.source_tier;
                return (
                  <div key={idx} className="flex items-center gap-2 flex-wrap">
                    {url ? (
                      <a
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center gap-1.5 text-xs text-[#178BFF] hover:underline truncate max-w-[260px]"
                      >
                        <ExternalLink size={11} className="shrink-0" />
                        <span className="truncate">{name}</span>
                      </a>
                    ) : (
                      <span className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A] truncate max-w-[260px]">{name}</span>
                    )}
                    {bucket && (
                      <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${sourceTierColor(tier)}`}>
                        {sourceLabel(bucket)}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* KEY CHECKS row */}
        <div className="flex flex-wrap gap-3 pt-1 border-t border-black/5 dark:border-white/5">
          {numSummary && (
            <CheckRow
              label={`Numeric: ${numSummary.label}`}
              status={numSummary.ok}
            />
          )}
          {tempSummary && (
            <CheckRow
              label={`Date/period: ${tempSummary.label}`}
              status={tempSummary.ok}
            />
          )}
          <CheckRow
            label="Primary source"
            status={hasPrimarySource ? true : null}
          />
          <CheckRow
            label="Independent corroboration"
            status={hasCorroboration ? true : null}
          />
        </div>

        {/* View Detailed Audit toggle */}
        <button
          onClick={() => setExpanded(!expanded)}
          className="self-start flex items-center gap-1.5 text-[11px] font-semibold text-[#178BFF] hover:text-[#0F7AE8] transition-colors mt-1"
        >
          <BookOpen size={13} />
          {expanded ? 'Hide detailed audit' : 'View detailed audit'}
          {expanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
        </button>
      </div>

      {/* ── DETAILED AUDIT PANEL ────────────────────────────────────── */}
      {expanded && (
        <div className="border-t border-black/10 dark:border-white/10 bg-[#F9F9F8] dark:bg-[#161616] p-5 flex flex-col gap-5 text-xs">

          {/* Investigation Pipeline */}
          <div>
            <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
              Investigation Pipeline
            </p>
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-[11px]">
              {['Extracted','Strategy Planned','Evidence Researched','Sources Tiered','Numbers Audited','Verdict'].map((step, i, arr) => (
                <span key={i} className="flex items-center gap-1.5">
                  <span className={`px-2 py-1 rounded border text-[10px] font-medium whitespace-nowrap ${
                    i === arr.length - 1
                      ? 'bg-[#178BFF]/10 text-[#178BFF] border-[#178BFF]/20'
                      : 'bg-white dark:bg-[#1A1A1A] border-black/5 dark:border-white/5 text-[#1A1A1A] dark:text-[#F0F0F0]'
                  }`}>
                    {i + 1}. {step}
                  </span>
                  {i < arr.length - 1 && <span className="text-[#9A9A9A]">→</span>}
                </span>
              ))}
            </div>
          </div>

          {/* Decision Rationale */}
          {reasons.length > 0 && (
            <div>
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
                Decision Rationale
              </p>
              <ul className="list-disc list-inside space-y-1 text-[#6B6B6B] dark:text-[#9A9A9A]">
                {reasons.map((r, i) => <li key={i} className="leading-relaxed">{r}</li>)}
              </ul>
            </div>
          )}

          {/* All Ranked Evidence */}
          {(rankedEntries.length > 0 || rawEvidencePool.length > 0) && (
            <div>
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
                All Evidence ({rankedEntries.length || rawEvidencePool.length} sources)
              </p>
              <div className="flex flex-col gap-2">
                {(rankedEntries.length > 0 ? rankedEntries : rawEvidencePool).map((ev, i) => {
                  const url = ev.url || ev.final_url;
                  const name = ev.source_name || ev.title || `Source ${i + 1}`;
                  const bucket = ev.source_type_bucket || ev.source_type;
                  const tier = ev.source_tier;
                  const isPrimary = ev.primary_source === true;
                  return (
                    <div key={i} className="bg-white dark:bg-[#1A1A1A] border border-black/5 dark:border-white/5 rounded-lg p-2.5 flex items-start justify-between gap-3">
                      <div className="flex flex-col gap-0.5 min-w-0">
                        {url ? (
                          <a href={url} target="_blank" rel="noreferrer"
                            className="text-[#178BFF] hover:underline flex items-center gap-1 font-medium truncate">
                            <ExternalLink size={10} className="shrink-0" />
                            <span className="truncate">{name}</span>
                          </a>
                        ) : (
                          <span className="font-medium text-[#1A1A1A] dark:text-[#F0F0F0] truncate">{name}</span>
                        )}
                        {ev.snippet && (
                          <p className="text-[#6B6B6B] dark:text-[#9A9A9A] line-clamp-2 leading-relaxed">{ev.snippet}</p>
                        )}
                      </div>
                      <div className="flex flex-col gap-1 shrink-0 items-end">
                        {bucket && (
                          <span className={`text-[9px] px-1.5 py-0.5 rounded font-semibold whitespace-nowrap ${sourceTierColor(tier)}`}>
                            {sourceLabel(bucket)}
                          </span>
                        )}
                        {isPrimary && (
                          <span className="text-[9px] px-1.5 py-0.5 rounded font-semibold bg-[#EAF3DE] text-[#3B6D11] dark:bg-[#3B6D11]/20 dark:text-[#8DD44B]">
                            Primary
                          </span>
                        )}
                        {ev.overall_score != null && (
                          <span className="text-[9px] text-[#9A9A9A]">score {(ev.overall_score * 100).toFixed(0)}%</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Full Numeric Audit */}
          {numFindings.length > 0 && (
            <div>
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
                Full Numeric Audit ({numFindings.length} comparisons)
              </p>
              <div className="flex flex-col gap-1.5">
                {numFindings.map((nf, idx) => (
                  <div key={idx} className="bg-white dark:bg-[#1A1A1A] border border-black/5 dark:border-white/5 rounded-lg p-2.5 flex flex-wrap items-center gap-3">
                    <div><span className="text-[#9A9A9A]">Claimed: </span><span className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">{nf.claim_raw || nf.claim_value}</span></div>
                    {nf.evidence_raw != null && (
                      <div><span className="text-[#9A9A9A]">Evidence: </span><span className="font-semibold text-[#178BFF]">{nf.evidence_raw || nf.evidence_value}</span></div>
                    )}
                    {nf.difference_percent != null && (
                      <div><span className="text-[#9A9A9A]">Δ: </span><span className="font-medium text-[#A32D2D]">{nf.difference_percent}%</span></div>
                    )}
                    <span className={`px-1.5 py-0.5 text-[9px] font-semibold rounded ${
                      ['exact_match','rounding_difference'].includes(nf.finding)
                        ? 'bg-[#EAF3DE] text-[#3B6D11]'
                        : nf.finding === 'insufficient_numeric_data'
                        ? 'bg-[#F5F5F3] text-[#6B6B6B]'
                        : 'bg-[#FAEEDA] text-[#854F0B]'
                    }`}>
                      {nf.finding.replace(/_/g, ' ').toUpperCase()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Full Temporal Audit */}
          {tempFindings.length > 0 && (
            <div>
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
                Full Temporal Audit ({tempFindings.length} findings)
              </p>
              <div className="flex flex-col gap-1.5">
                {tempFindings.map((tf, idx) => (
                  <div key={idx} className="bg-white dark:bg-[#1A1A1A] border border-black/5 dark:border-white/5 rounded-lg p-2 flex items-center justify-between gap-3">
                    <span className="text-[#6B6B6B] dark:text-[#9A9A9A]">{tf.finding.replace(/_/g, ' ')}</span>
                    <span className="px-1.5 py-0.5 text-[9px] font-semibold rounded bg-[#F5F5F3] dark:bg-[#252525] text-[#6B6B6B] dark:text-[#F0F0F0]">
                      TEMPORAL
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Supporting vs Challenging */}
          {(supportingEv.length > 0 || challengingEv.length > 0) && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {supportingEv.length > 0 && (
                <div className="bg-[#EAF3DE]/40 border border-[#3B6D11]/20 p-3 rounded-lg">
                  <div className="flex items-center gap-1.5 text-[#3B6D11] font-semibold text-[10px] mb-1.5">
                    <CheckCircle2 size={12} />
                    Supporting Evidence ({supportingEv.length})
                  </div>
                  {supportingEv.map((ev, i) => (
                    <div key={i} className="text-[#6B6B6B] dark:text-[#F0F0F0] text-[10px] truncate">
                      • {ev.source_name || ev.evidence_id || `Source ${i+1}`}
                    </div>
                  ))}
                </div>
              )}
              {challengingEv.length > 0 && (
                <div className="bg-[#FCEBEB]/40 border border-[#A32D2D]/20 p-3 rounded-lg">
                  <div className="flex items-center gap-1.5 text-[#A32D2D] font-semibold text-[10px] mb-1.5">
                    <XCircle size={12} />
                    Challenging Evidence ({challengingEv.length})
                  </div>
                  {challengingEv.map((ev, i) => (
                    <div key={i} className="text-[#6B6B6B] dark:text-[#F0F0F0] text-[10px] truncate">
                      • {ev.source_name || ev.evidence_id || `Source ${i+1}`}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Contradiction Analysis */}
          {conflictGroups.length > 0 && (
            <div>
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
                Contradiction Analysis ({conflictGroups.length} conflict groups)
              </p>
              {conflictGroups.slice(0, 5).map((cg, i) => (
                <div key={i} className="bg-white dark:bg-[#1A1A1A] border border-black/5 dark:border-white/5 rounded p-2 mb-1.5 text-[#6B6B6B] dark:text-[#9A9A9A]">
                  {cg.dimension || cg.type || `Conflict ${i + 1}`}: {cg.resolution_outcome || cg.resolution || 'Analyzed'}
                </div>
              ))}
            </div>
          )}

          {/* Atomic sub-claims */}
          {atomicList.length > 0 && (
            <div>
              <p className="font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mb-2 uppercase tracking-wider text-[10px]">
                Compound Atomic Sub-claims
              </p>
              <div className="flex flex-col gap-1.5">
                {atomicList.map((at, i) => {
                  const text = at.claim || at.text || `Sub-claim ${i+1}`;
                  const v = at.verdict || at.status || 'VERIFIED';
                  return (
                    <div key={i} className="flex items-center justify-between gap-3 bg-white dark:bg-[#1A1A1A] border border-black/5 dark:border-white/5 p-2.5 rounded-lg">
                      <span className="text-[#1A1A1A] dark:text-[#F0F0F0] font-medium">{text}</span>
                      <StatusBadge status={v} />
                    </div>
                  );
                })}
              </div>
            </div>
          )}

        </div>
      )}
    </div>
  );
}
