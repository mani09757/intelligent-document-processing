import React, { useState, useRef } from 'react';
import { uploadDocument, validatePdfFile } from '../../api/documents';
import { ApiClientError } from '../../api/client';
import { Modal } from '../common/Modal';
import { Upload, FileText, AlertCircle, CheckCircle2 } from 'lucide-react';

interface UploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUploadSuccess: (docId: string) => void;
}

export const UploadModal: React.FC<UploadModalProps> = ({ isOpen, onClose, onUploadSuccess }) => {
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const validateAndSetFile = (selectedFile: File) => {
    const err = validatePdfFile(selectedFile);
    if (err) {
      setErrorMsg(err);
      setFile(null);
      return;
    }
    setFile(selectedFile);
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setErrorMsg(null);
    setSuccessMsg(null);

    try {
      const response = await uploadDocument(file);
      setSuccessMsg(`Document '${response.filename}' queued for background ingestion.`);
      setTimeout(() => {
        onUploadSuccess(response.id);
        onClose();
      }, 900);
    } catch (err: unknown) {
      if (err instanceof ApiClientError) {
        if (err.status === 413) {
          setErrorMsg('File exceeds backend maximum upload limit of 10 MB.');
        } else if (err.status === 415) {
          setErrorMsg('Unsupported file format. Only valid PDF files with %PDF- header are accepted.');
        } else if (err.status === 429) {
          setErrorMsg('Upload rate limit reached (10 uploads/min). Please wait a moment.');
        } else {
          setErrorMsg(err.message);
        }
      } else if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Failed to upload document.');
      }
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Ingest PDF Document"
      icon={<Upload size={14} color="var(--color-primary)" />}
      maxWidth="440px"
      disableClose={uploading}
    >
      <div style={{ padding: '16px' }}>
        {errorMsg && (
          <div className="callout callout-error" style={{ marginBottom: '14px', fontSize: '12.5px' }}>
            <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{errorMsg}</span>
          </div>
        )}

        {successMsg && (
          <div
            className="callout"
            style={{
              borderColor: 'rgba(22, 163, 74, 0.28)',
              backgroundColor: 'var(--color-emerald-subtle)',
              color: 'var(--color-emerald)',
              marginBottom: '14px',
              fontSize: '12.5px',
            }}
          >
            <CheckCircle2 size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{successMsg}</span>
          </div>
        )}

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            setErrorMsg(null);
            if (e.dataTransfer.files?.[0]) validateAndSetFile(e.dataTransfer.files[0]);
          }}
          onClick={() => fileInputRef.current?.click()}
          style={{
            border: `1.5px dashed ${isDragging ? 'var(--color-primary)' : 'var(--border-medium)'}`,
            borderRadius: '10px',
            backgroundColor: isDragging ? 'var(--color-primary-subtle)' : 'var(--bg-subtle)',
            padding: '24px 16px',
            textAlign: 'center',
            cursor: 'pointer',
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            style={{ display: 'none' }}
            onChange={(e) => {
              setErrorMsg(null);
              if (e.target.files?.[0]) validateAndSetFile(e.target.files[0]);
            }}
          />

          <Upload
            size={24}
            color={isDragging ? 'var(--color-primary)' : 'var(--text-muted)'}
            style={{ margin: '0 auto 8px' }}
          />
          <div style={{ fontSize: '13px', fontWeight: 500, color: 'var(--text-primary)' }}>
            {file ? file.name : 'Click to select or drag PDF file here'}
          </div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-muted)', marginTop: '4px' }}>
            {file ? `${(file.size / 1024 / 1024).toFixed(2)} MB — Ready to upload` : 'PDF files up to 10 MB supported'}
          </div>
        </div>

        {file && (
          <div
            style={{
              marginTop: '12px',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '8px 10px',
              background: 'var(--bg-subtle)',
              borderRadius: '8px',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <FileText size={14} color="var(--color-primary)" />
            <span style={{ fontSize: '12px', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {file.name}
            </span>
            <span className="font-mono tabular-nums" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
              {(file.size / 1024).toFixed(0)} KB
            </span>
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', marginTop: '18px' }}>
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={uploading}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" disabled={!file || uploading} onClick={handleUpload}>
            {uploading ? 'Ingesting PDF...' : 'Upload & Process'}
          </button>
        </div>
      </div>
    </Modal>
  );
};
