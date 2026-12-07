import React, { useEffect, useState } from 'react';
import { listDocuments } from '../api/documents';
import type { DocumentRead } from '../api/types';
import { useAuth } from '../context/AuthContext';
import { RagQueryPanel } from '../components/workspace/RagQueryPanel';
import { AlertCircle } from 'lucide-react';

interface AIAssistantPageProps {
  onQueryComplete: (
    latencyMs: number,
    modelUsed: string,
    question?: string,
    totalMs?: number,
    timing?: Record<string, number | undefined>
  ) => void;
}

export const AIAssistantPage: React.FC<AIAssistantPageProps> = ({ onQueryComplete }) => {
  const { isAuthenticated } = useAuth();
  const [docs, setDocs] = useState<DocumentRead[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    listDocuments()
      .then((list) => {
        setDocs(list);
        setErrorMsg(null);
        if (list.length > 0) setSelectedDocId(list[0].id);
      })
      .catch((err) => setErrorMsg(err instanceof Error ? err.message : 'Failed to load documents.'));
  }, [isAuthenticated]);

  const selectedDoc = docs.find((d) => d.id === selectedDocId) || null;

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', maxWidth: '960px', margin: '0 auto', padding: '16px 24px', gap: '12px' }}>
      {errorMsg && (
        <div className="callout callout-error">
          <AlertCircle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="panel" style={{ padding: '12px 16px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: '14px' }}>Dedicated AI Document Assistant</div>
          <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
            Query a specific PDF or your entire document collection.
          </div>
        </div>
        <select
          value={selectedDocId}
          onChange={(e) => setSelectedDocId(e.target.value)}
          style={{ minWidth: '240px', fontSize: '12.5px' }}
        >
          <option value="">All User Documents</option>
          {docs.map((d) => (
            <option key={d.id} value={d.id}>
              {d.filename} ({d.chunk_count} chunks)
            </option>
          ))}
        </select>
      </div>

      <div className="panel" style={{ flex: 1, overflow: 'hidden' }}>
        <RagQueryPanel selectedDoc={selectedDoc} onQueryComplete={onQueryComplete} />
      </div>
    </div>
  );
};
