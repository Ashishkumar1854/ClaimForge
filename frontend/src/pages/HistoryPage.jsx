import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText, Inbox, Upload, X, Search, ShieldCheck,
  CheckCircle2, Download, ExternalLink, Database, Filter
} from 'lucide-react';
import StatusBadge from '../components/StatusBadge';
import TrustScoreRing from '../components/TrustScoreRing';
import { formatDate } from '../utils/date';
import { downloadJSON } from '../utils/export';
import { getAllReports, deleteReport, getReport } from '../api/client';

export default function HistoryPage() {
  const navigate = useNavigate();
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        setLoading(true);
        const data = await getAllReports();
        setHistory(data || []);
      } catch (err) {
        console.error('Error fetching history:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchHistory();
  }, []);

  const handleDelete = async (e, id) => {
    e.stopPropagation();
    try {
      await deleteReport(id);
      setHistory(prev => prev.filter(report => report.id !== id));
    } catch (err) {
      console.error('Error deleting report:', err);
    }
  };

  const handleExport = async (e, report) => {
    e.stopPropagation();
    try {
      const fullReport = await getReport(report.id);
      downloadJSON(fullReport || report, `report-${report.id}`);
    } catch (err) {
      downloadJSON(report, `report-${report.id}`);
    }
  };

  const getWorstStatus = (summary) => {
    if (!summary) return { status: 'VERIFIED', count: 0 };
    if (summary.false > 0) return { status: 'FALSE', count: summary.false };
    if (summary.inaccurate > 0) return { status: 'INACCURATE', count: summary.inaccurate };
    if (summary.insufficient > 0) return { status: 'INSUFFICIENT_EVIDENCE', count: summary.insufficient };
    return { status: 'VERIFIED', count: summary.verified };
  };

  // Filtered history list
  const filteredHistory = history.filter(item => {
    const matchesSearch = item.filename?.toLowerCase().includes(searchTerm.toLowerCase());
    if (statusFilter === 'ALL') return matchesSearch;
    const worst = getWorstStatus(item.summary).status;
    return matchesSearch && worst === statusFilter;
  });

  // Calculate summary stats
  const totalAudited = history.length;
  const totalClaimsChecked = history.reduce((sum, h) => sum + (h.summary?.total || 0), 0);
  const avgTrustScore = totalAudited > 0
    ? Math.round(history.reduce((sum, h) => sum + (h.trustScore || 0), 0) / totalAudited)
    : 0;

  if (loading) {
    return (
      <div className="p-6 max-w-5xl mx-auto flex flex-col gap-6 w-full mt-2 animate-pulse">
        <div className="h-8 w-48 bg-black/10 dark:bg-white/10 rounded-md" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[1,2,3].map(i => (
            <div key={i} className="h-20 bg-black/10 dark:bg-white/10 rounded-xl" />
          ))}
        </div>
        <div className="flex flex-col gap-3 mt-2">
          {[1,2,3].map(i => (
            <div key={i} className="h-24 bg-black/10 dark:bg-white/10 rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  if (!history || history.length === 0) {
    return (
      <div className="p-6 max-w-3xl mx-auto flex flex-col items-center justify-center text-center gap-5 mt-16">
        <div className="w-16 h-16 rounded-full bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center">
          <Inbox size={32} />
        </div>
        <div>
          <h2 className="text-xl font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">No Audit History Yet</h2>
          <p className="text-sm text-[#6B6B6B] dark:text-[#9A9A9A] mt-1 max-w-md">
            Upload your first PDF document to run claim intelligence and build your verification audit history.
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

  return (
    <div className="p-6 max-w-5xl mx-auto flex flex-col gap-6 w-full mt-2">
      
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4 border-b border-black/10 dark:border-white/10 pb-4">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#178BFF]">
            Audit History &amp; Archive
          </span>
          <h1 className="text-2xl font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] mt-0.5">
            Previous Document Checks
          </h1>
        </div>

        <button
          onClick={() => navigate('/')}
          className="flex items-center gap-2 px-4 py-2 bg-[#178BFF] hover:bg-[#0F7AE8] text-white text-sm font-medium rounded-lg transition-colors"
        >
          <Upload size={16} />
          Audit New PDF
        </button>
      </div>

      {/* Overview Stats Bar */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center">
            <FileText size={20} />
          </div>
          <div>
            <p className="text-xl font-bold text-[#1A1A1A] dark:text-[#F0F0F0]">{totalAudited}</p>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Documents Audited</p>
          </div>
        </div>

        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-[#3B6D11]/10 text-[#3B6D11] flex items-center justify-center">
            <CheckCircle2 size={20} />
          </div>
          <div>
            <p className="text-xl font-bold text-[#1A1A1A] dark:text-[#F0F0F0]">{totalClaimsChecked}</p>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Claims Checked</p>
          </div>
        </div>

        <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center">
            <ShieldCheck size={20} />
          </div>
          <div>
            <p className="text-xl font-bold text-[#1A1A1A] dark:text-[#F0F0F0]">{avgTrustScore}%</p>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9A9A9A]">Average Trust Score</p>
          </div>
        </div>
      </div>

      {/* Search & Filter Bar */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="relative flex-1 min-w-[240px]">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#9A9A9A]" />
          <input
            type="text"
            placeholder="Search report by filename..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-4 py-2 bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-lg text-sm text-[#1A1A1A] dark:text-[#F0F0F0] placeholder-[#9A9A9A] focus:outline-none focus:border-[#178BFF]"
          />
        </div>

        <div className="flex items-center gap-1 overflow-x-auto">
          {['ALL', 'VERIFIED', 'INACCURATE', 'FALSE', 'INSUFFICIENT_EVIDENCE'].map(st => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors whitespace-nowrap ${
                statusFilter === st
                  ? 'bg-[#EBEBEB] dark:bg-[#252525] text-[#1A1A1A] dark:text-[#F0F0F0]'
                  : 'text-[#6B6B6B] dark:text-[#9A9A9A] hover:bg-[#F5F5F3] dark:hover:bg-[#1A1A1A]'
              }`}
            >
              {st.replace(/_/g, ' ')}
            </button>
          ))}
        </div>
      </div>

      {/* History Cards List */}
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9A9A9A] mb-3">
          Audited Reports ({filteredHistory.length})
        </p>

        <div className="flex flex-col gap-3">
          {filteredHistory.length > 0 ? (
            filteredHistory.map((report) => {
              const worst = getWorstStatus(report.summary);
              const summary = report.summary || {};

              return (
                <div
                  key={report.id}
                  onClick={() => navigate(`/results/${report.id}`)}
                  className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-4 flex items-center justify-between gap-4 cursor-pointer hover:bg-[#F9F9F8] dark:hover:bg-[#1E1E1E] transition-all shadow-sm"
                >
                  <div className="flex items-center gap-3.5 min-w-0 flex-1">
                    <div className="shrink-0">
                      <TrustScoreRing score={report.trustScore || 0} />
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="font-semibold text-[15px] text-[#1A1A1A] dark:text-[#F0F0F0] truncate">
                          {report.filename}
                        </p>
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-[#F5F5F3] dark:bg-[#252525] text-[#6B6B6B] dark:text-[#9A9A9A] shrink-0">
                          {summary.total || 0} claims
                        </span>
                      </div>

                      <div className="flex items-center gap-3 text-xs text-[#6B6B6B] dark:text-[#9A9A9A] mt-1 flex-wrap">
                        <span>Analyzed {formatDate(report.createdAt)}</span>
                        <span>•</span>
                        <span className="text-[#3B6D11] font-medium">{summary.verified || 0} Verified</span>
                        <span>•</span>
                        <span className="text-[#A32D2D] font-medium">{(summary.false || 0) + (summary.inaccurate || 0)} False/Inaccurate</span>
                        <span>•</span>
                        <span className="text-[#854F0B] font-medium">{summary.insufficient || 0} Insufficient</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <StatusBadge status={worst.status} />

                    <button
                      onClick={(e) => handleExport(e, report)}
                      className="p-2 text-[#6B6B6B] hover:text-[#178BFF] hover:bg-[#178BFF]/10 rounded-lg transition-colors"
                      title="Export JSON"
                    >
                      <Download size={15} />
                    </button>

                    <button
                      onClick={(e) => handleDelete(e, report.id)}
                      className="p-2 text-[#6B6B6B] hover:text-[#A32D2D] hover:bg-[#FCEBEB] dark:hover:bg-[#A32D2D]/20 rounded-lg transition-colors"
                      title="Delete report"
                    >
                      <X size={15} />
                    </button>
                  </div>
                </div>
              );
            })
          ) : (
            <div className="py-12 text-center text-[#6B6B6B] dark:text-[#9A9A9A] text-sm bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl">
              No matching reports found for your search/filter.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
