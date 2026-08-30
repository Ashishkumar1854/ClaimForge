import { useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { FileText, Clock, AlertCircle, ShieldCheck } from 'lucide-react';
import ProcessingSteps from '../components/ProcessingSteps';
import { useReportStatus } from '../hooks/useReportStatus';

const STEP_PERCENTAGES = {
  parsing: 15,
  extracting: 35,
  searching: 60,
  verifying: 85,
  building: 95,
  complete: 100
};

export default function ProcessingPage() {
  const { reportId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { currentStep, searchProgress, status, error } = useReportStatus(reportId);

  const filename = location.state?.filename || 'document.pdf';
  const fileSize = location.state?.fileSize || null;
  const errorMessage = typeof error === 'string'
    ? error
    : error?.message || error?.error?.message || 'Analysis failed. Please try again.';

  useEffect(() => {
    if (status === 'complete') {
      const timer = setTimeout(() => {
        navigate(`/results/${reportId}`);
      }, 500);
      return () => clearTimeout(timer);
    }
  }, [status, navigate, reportId]);

  if (status === 'error' || error) {
    return (
      <div className="p-6 max-w-3xl mx-auto flex flex-col items-center justify-center h-[50vh] text-center gap-4 mt-4">
        <div className="w-16 h-16 rounded-full bg-[#FCEBEB] text-[#A32D2D] flex items-center justify-center">
          <AlertCircle size={32} />
        </div>
        <p className="text-lg font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">{errorMessage}</p>
        <button
          onClick={() => navigate('/')}
          className="px-4 py-2 bg-[#178BFF] hover:bg-[#0F7AE8] text-white text-sm font-medium rounded-lg transition-colors mt-2"
        >
          Go Back
        </button>
      </div>
    );
  }

  const formatFileSize = (bytes) => {
    if (!bytes) return '';
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  };

  const percentage = STEP_PERCENTAGES[currentStep] || 15;

  return (
    <div className="p-6 max-w-3xl mx-auto flex flex-col gap-6 w-full mt-4">
      {/* Header Section */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-[#EBEBEB] dark:bg-[#252525] flex items-center justify-center text-[#1A1A1A] dark:text-[#F0F0F0]">
            <FileText size={20} />
          </div>
          <div>
            <h1 className="text-[15px] font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">{filename}</h1>
            {fileSize && (
              <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A]">{formatFileSize(fileSize)}</p>
            )}
          </div>
        </div>
        
        {/* Processing Badge */}
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-[#178BFF]/10 text-[#178BFF]">
          <span className="w-2 h-2 rounded-full bg-[#178BFF] animate-ping" />
          Investigating
        </span>
      </div>

      {/* Progress Bar */}
      <div className="w-full">
        <div className="flex justify-between text-xs text-[#6B6B6B] dark:text-[#9A9A9A] mb-2">
          <span>Investigation Progress</span>
          <span>{percentage}%</span>
        </div>
        <div className="h-2 w-full bg-[#EBEBEB] dark:bg-[#252525] rounded-full overflow-hidden">
          <div 
            className="h-full bg-[#178BFF] transition-all duration-500 ease-out rounded-full"
            style={{ width: `${percentage}%` }}
          />
        </div>
      </div>

      {/* Investigation Pipeline Card */}
      <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-6">
        <div className="flex items-center gap-2 mb-4 pb-3 border-b border-black/5 dark:border-white/5">
          <ShieldCheck size={18} className="text-[#178BFF]" />
          <h3 className="text-sm font-semibold text-[#1A1A1A] dark:text-[#F0F0F0] uppercase tracking-wider">
            Verification Pipeline Status
          </h3>
        </div>
        <ProcessingSteps currentStep={currentStep} searchProgress={searchProgress} />
      </div>

      {/* Estimated Time Card */}
      <div className="bg-[#F5F5F3] dark:bg-[#252525] rounded-xl p-4 flex items-center justify-center gap-2 text-sm text-[#6B6B6B] dark:text-[#9A9A9A] border border-black/5 dark:border-white/5">
        <Clock size={16} />
        <span>Executing multi-stage claim verification & contradiction audit...</span>
      </div>
    </div>
  );
}
