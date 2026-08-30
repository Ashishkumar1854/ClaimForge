import { useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDropzone } from 'react-dropzone';
import { FileText, Upload, CheckCircle, AlertCircle, Cpu, Search, ShieldAlert, Award } from 'lucide-react';
import { uploadPDF } from '../api/client';

export default function UploadPage() {
  const [file, setFile] = useState(null);
  const [error, setError] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const navigate = useNavigate();

  const onDrop = useCallback((acceptedFiles, fileRejections) => {
    setError('');

    if (fileRejections.length > 0) {
      setError('Please upload a valid PDF document under 20MB');
      setFile(null);
      return;
    }

    if (acceptedFiles.length > 0) {
      setFile(acceptedFiles[0]);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    maxSize: 20 * 1024 * 1024, // 20MB
    multiple: false
  });

  const handleUpload = async () => {
    if (!file) return;
    setIsUploading(true);
    try {
      const response = await uploadPDF(file);
      navigate(`/processing/${response.reportId}`, {
        state: { filename: file.name, fileSize: file.size }
      });
    } catch (err) {
      setError('An error occurred during upload. Please check backend connection.');
    } finally {
      setIsUploading(false);
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  };

  return (
    <div className="p-6 max-w-5xl mx-auto flex flex-col gap-10">
      {/* Header */}
      <div className="flex flex-col gap-2 text-center mt-4">
        <h1 className="text-2xl font-semibold text-[#1A1A1A] dark:text-[#F0F0F0]">
          Verify what your document claims.
        </h1>
        <p className="text-sm text-[#6B6B6B] dark:text-[#9A9A9A] max-w-2xl mx-auto">
          ClaimForge extracts factual assertions, plans targeted web research, prioritizes primary authoritative sources, searches counter-evidence, checks numbers and dates, resolves contradictions, and delivers an auditable judgment.
        </p>
      </div>

      {/* Upload Dropzone Card */}
      <div className="flex flex-col gap-3 max-w-3xl mx-auto w-full">
        <div
          {...getRootProps()}
          className={`relative border-2 border-dashed rounded-xl p-8 flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors min-h-[220px]
            ${isDragActive ? 'border-[#178BFF] bg-[#178BFF]/5' : 'border-black/10 dark:border-white/10 hover:border-black/20 dark:hover:border-white/20 bg-white dark:bg-[#1A1A1A]'}
          `}
        >
          <input {...getInputProps()} />

          {file ? (
            <div className="flex flex-col items-center justify-center gap-2 text-[#1A1A1A] dark:text-[#F0F0F0]">
              <div className="w-12 h-12 rounded-full bg-[#EAF3DE] text-[#3B6D11] flex items-center justify-center mb-1">
                <CheckCircle size={24} />
              </div>
              <p className="font-medium text-sm text-center">{file.name}</p>
              <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A]">{formatFileSize(file.size)}</p>
            </div>
          ) : (
            <>
              <div className="w-12 h-12 rounded-full bg-[#F5F5F3] dark:bg-[#252525] flex items-center justify-center text-[#6B6B6B] dark:text-[#9A9A9A] mb-1">
                <FileText size={24} />
              </div>
              <p className="text-sm font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">
                Drag & drop your PDF report, or browse files
              </p>
              <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A]">
                Supports PDFs up to 20MB · SEC filings, press releases, market reports
              </p>
            </>
          )}
        </div>

        {error && (
          <div className="flex items-center gap-1.5 text-xs font-medium text-[#A32D2D] bg-[#FCEBEB] px-3 py-2 rounded-lg self-center mt-2">
            <AlertCircle size={14} />
            {error}
          </div>
        )}

        <button
          onClick={handleUpload}
          disabled={!file || isUploading}
          className={`self-center flex items-center gap-2 px-6 py-2.5 rounded-lg text-sm font-medium transition-colors mt-2
            ${file && !isUploading
              ? 'bg-[#178BFF] hover:bg-[#0F7AE8] text-white shadow-sm'
              : 'bg-black/5 dark:bg-white/5 text-[#9A9A9A] cursor-not-allowed'
            }
          `}
        >
          <Upload size={16} />
          {isUploading ? 'Initializing Investigation...' : 'Audit Document'}
        </button>
      </div>

      {/* 4 Pipeline Stage Cards */}
      <div>
        <p className="text-center text-[11px] font-semibold uppercase tracking-wider text-[#9A9A9A] mb-4">
          Evidence-Driven Verification Pipeline
        </p>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-5 flex flex-col gap-2">
            <div className="w-8 h-8 rounded-lg bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center mb-1">
              <Cpu size={18} />
            </div>
            <p className="text-xs font-semibold text-[#178BFF] uppercase tracking-wide">Stage 1</p>
            <p className="text-[15px] font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">Claim Intelligence</p>
            <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A] leading-relaxed">
              Extracts assertions, figures, dates & decomposes compound statements into atomic sub-claims.
            </p>
          </div>

          <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-5 flex flex-col gap-2">
            <div className="w-8 h-8 rounded-lg bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center mb-1">
              <Search size={18} />
            </div>
            <p className="text-xs font-semibold text-[#178BFF] uppercase tracking-wide">Stage 2</p>
            <p className="text-[15px] font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">Evidence Research</p>
            <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A] leading-relaxed">
              Executes targeted web research, prioritizing primary filings and independent authoritative disclosures.
            </p>
          </div>

          <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-5 flex flex-col gap-2">
            <div className="w-8 h-8 rounded-lg bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center mb-1">
              <ShieldAlert size={18} />
            </div>
            <p className="text-xs font-semibold text-[#178BFF] uppercase tracking-wide">Stage 3</p>
            <p className="text-[15px] font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">Adversarial Verification</p>
            <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A] leading-relaxed">
              Searches counter-evidence, checks numerical scale, normalizes dates, and resolves scope contradictions.
            </p>
          </div>

          <div className="bg-white dark:bg-[#1A1A1A] border border-black/10 dark:border-white/10 rounded-xl p-5 flex flex-col gap-2">
            <div className="w-8 h-8 rounded-lg bg-[#178BFF]/10 text-[#178BFF] flex items-center justify-center mb-1">
              <Award size={18} />
            </div>
            <p className="text-xs font-semibold text-[#178BFF] uppercase tracking-wide">Stage 4</p>
            <p className="text-[15px] font-medium text-[#1A1A1A] dark:text-[#F0F0F0]">Final Judgment</p>
            <p className="text-xs text-[#6B6B6B] dark:text-[#9A9A9A] leading-relaxed">
              Produces non-majority-vote verdicts: Verified, Inaccurate, False, or Insufficient Evidence.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
