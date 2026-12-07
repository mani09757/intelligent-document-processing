import React, { useState, useRef } from 'react';
import { uploadDocument, getDocumentDetails, validatePdfFile } from '../api/documents';
import { ApiClientError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { Upload, FileText, AlertCircle, CheckCircle2, ArrowRight, LogIn } from 'lucide-react';

interface UploadPageProps {
  onOpenDocuments: () => void;
}

export const UploadPage: React.FC<UploadPageProps> = ({ onOpenDocuments }) => {
  const { isAuthenticated, openAuthModal } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [uploadedId, setUploadedId] = useState<string | null>(null);
  const [stage, setStage] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const validateFile = (selected: File) => {
    const err = validatePdfFile(selected);
    setErrorMsg(err);
    if (!err) setFile(selected);
  };

  const handleUpload = async () => {
    if (!file || !isAuthenticated) return;
    setUploading(true);
    setErrorMsg(null);
    setUploadedId(null);

    try {
      const res = await uploadDocument(file);
      setUploadedId(res.id);
      setStatus(res.status);
      setStage('uploaded');

      const poll = setInterval(async () => {
        try {
          const det = await getDocumentDetails(res.id);
          setStatus(det.status);
          setStage(det.progress_stage || det.status);
          if (det.status === 'completed' || det.status === 'failed') {
            clearInterval(poll);
            if (det.status === 'failed') {
              setErrorMsg(det.error_message || 'Document ingestion failed.');
            }
          }
        } catch {
          clearInterval(poll);
        }
      }, 2000);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMsg(err.message);
      } else if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Upload failed.');
      }
    } finally {
      setUploading(false);
    }
  };

  return (
    <div style={{ height: '100%', overflowY: 'auto', padding: '24px 28px', maxWidth: '760px', margin: '0 auto' }}>
      <h1 style={{ fontSize: '20px', fontWeight: 700, marginBottom: '4px' }}>Upload PDF Document</h1>
      <p style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '20px' }}>
        Ingest digital or scanned PDFs into the PostgreSQL &amp; FAISS RAG pipeline.
      </p>

      {!isAuthenticated ? (
        <div className="panel" style={{ padding: '28px', textAlign: 'center' }}>
          <p style={{ marginBottom: '12px', color: 'var(--text-secondary)' }}>
            Sign in to upload and index documents under your private workspace.
          </p>
          <button type="button" className="btn btn-primary" onClick={openAuthModal}>
            <LogIn size={14} />
            <span>Sign In</span>
          </button>
        </div>
      ) : (
        <div className="panel" style={{ padding: '24px' }}>
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              if (e.dataTransfer.files?.[0]) validateFile(e.dataTransfer.files[0]);
            }}
            onClick={() => inputRef.current?.click()}
            style={{
              border: `2px dashed ${isDragging ? 'var(--color-primary)' : 'var(--border-medium)'}`,
              borderRadius: '8px',
              padding: '36px 20px',
              textAlign: 'center',
              cursor: 'pointer',
              backgroundColor: isDragging ? 'var(--color-primary-subtle)' : 'var(--bg-subtle)',
              marginBottom: '16px',
            }}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,application/pdf"
              style={{ display: 'none' }}
              onChange={(e) => {
                if (e.target.files?.[0]) validateFile(e.target.files[0]);
              }}
            />
            <Upload size={28} color="var(--color-primary)" style={{ marginBottom: '8px' }} />
            <div style={{ fontWeight: 600, fontSize: '14px' }}>
              {file ? file.name : 'Drop a PDF here or click to browse'}
            </div>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px' }}>
              {file ? `${(file.size / 1024).toFixed(1)} KB • Ready to upload` : 'Supports .pdf files up to 10 MB'}
            </div>
          </div>

          {errorMsg && (
            <div className="callout callout-warn" style={{ marginBottom: '14px' }}>
              <AlertCircle size={15} />
              <span>{errorMsg}</span>
            </div>
          )}

          {uploadedId && (
            <div
              className="callout"
              style={{
                marginBottom: '14px',
                borderColor: 'rgba(22, 163, 74, 0.3)',
                backgroundColor: 'var(--color-emerald-subtle)',
                color: 'var(--text-primary)',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <CheckCircle2 size={15} color="var(--color-emerald)" />
                <span>
                  Status: <strong>{status}</strong> (stage: <code>{stage}</code>)
                </span>
              </div>
              <button type="button" className="btn btn-primary" onClick={onOpenDocuments}>
                <span>Open in Documents</span>
                <ArrowRight size={13} />
              </button>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            {file && (
              <button type="button" className="btn btn-secondary" onClick={() => setFile(null)} disabled={uploading}>
                Clear
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary"
              disabled={!file || uploading}
              onClick={handleUpload}
            >
              <FileText size={14} />
              <span>{uploading ? 'Uploading...' : 'Start Ingestion'}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
