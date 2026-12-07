import React, { useEffect, useState } from 'react';
import { listDocuments } from '../api/documents';
import type { DocumentRead } from '../api/types';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/common/StatusBadge';
import { ArrowRight, CheckCircle2, Clock, AlertCircle } from 'lucide-react';

const INGESTION_STAGES = [
  'PDF Upload',
  'Validation',
  'Text Extraction / OCR',
  'Chunking',
  'Embeddings',
  'FAISS Indexing',
  'PostgreSQL Persistence',
  'Ready',
];

export const ProcessingPipelinePage: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const [docs, setDocs] = useState<DocumentRead[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    listDocuments()
      .then((res) => {
        setDocs(res);
        setErrorMsg(null);
      })
      .catch((err) => setErrorMsg(err instanceof Error ? err.message : 'Failed to load pipeline states.'));
  }, [isAuthenticated]);

  return (
    <div className="page-container">
      <h1 className="page-title">Processing Pipeline</h1>
      <p className="page-subtitle">
        End-to-end document ingestion architecture and live document-specific pipeline stages.
      </p>

      {errorMsg && (
        <div className="callout callout-error" style={{ marginBottom: '16px' }}>
          <AlertCircle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="panel" style={{ padding: '18px', marginBottom: '20px' }}>
        <div className="kpi-label" style={{ marginBottom: '12px' }}>Ingestion Pipeline Architecture</div>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
          {INGESTION_STAGES.map((stage, idx) => (
            <React.Fragment key={stage}>
              <div
                style={{
                  padding: '8px 12px',
                  borderRadius: '8px',
                  backgroundColor: 'var(--color-primary-subtle)',
                  color: 'var(--color-primary)',
                  fontWeight: 600,
                  fontSize: '12px',
                }}
              >
                {stage}
              </div>
              {idx < INGESTION_STAGES.length - 1 && <ArrowRight size={14} color="var(--text-secondary)" />}
            </React.Fragment>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <span style={{ fontWeight: 600, fontSize: '14px' }}>Document Execution States</span>
        </div>
        {!isAuthenticated ? (
          <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            Sign in to view document processing states.
          </div>
        ) : docs.length === 0 ? (
          <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            No documents found.
          </div>
        ) : (
          <div className="data-table-container" style={{ border: 'none', borderRadius: 0 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Status</th>
                  <th>Current Stage</th>
                  <th>Chunks</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {docs.map((doc) => (
                  <tr key={doc.id}>
                    <td style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{doc.filename}</td>
                    <td>
                      <StatusBadge
                        status={doc.status}
                        hasWarning={Boolean(doc.error_message)}
                        icon={
                          doc.status === 'completed' ? (
                            <CheckCircle2 size={11} />
                          ) : doc.status === 'failed' ? (
                            <AlertCircle size={11} />
                          ) : (
                            <Clock size={11} />
                          )
                        }
                      />
                    </td>
                    <td className="font-mono">{doc.progress_stage || '—'}</td>
                    <td className="font-mono">{doc.chunk_count}</td>
                    <td style={{ fontSize: '12px' }}>{doc.error_message || 'OK'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
