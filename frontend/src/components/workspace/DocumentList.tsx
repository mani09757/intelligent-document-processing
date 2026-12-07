import React, { useState, useEffect, useCallback, useRef } from 'react';
import { deleteDocument, listDocuments } from '../../api/documents';
import type { DocumentRead } from '../../api/types';
import { StatusBadge } from '../common/StatusBadge';
import { useAuth } from '../../context/AuthContext';
import { Search, Plus, FileText, RefreshCw, X, PanelLeftClose, Trash2 } from 'lucide-react';

interface DocumentListProps {
  selectedDocId: string | null;
  onSelectDocument: (doc: DocumentRead) => void;
  onOpenUpload: () => void;
  refreshTrigger: number;
  onCollapse?: () => void;
  onDocumentsLoaded?: (docs: DocumentRead[]) => void;
}

export const DocumentList: React.FC<DocumentListProps> = ({
  selectedDocId,
  onSelectDocument,
  onOpenUpload,
  refreshTrigger,
  onCollapse,
  onDocumentsLoaded,
}) => {
  const [documents, setDocuments] = useState<DocumentRead[]>([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [loading, setLoading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const initialMountRef = useRef(true);
  const { isAuthenticated } = useAuth();

  const fetchDocs = useCallback(async (searchQuery?: string) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await listDocuments(searchQuery);
      setDocuments(data);
      onDocumentsLoaded?.(data);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load documents.');
    } finally {
      setLoading(false);
    }
  }, [onDocumentsLoaded]);

  // The parent remounts this list (key = signed-in user), so account changes
  // start from empty state; while signed out there is nothing to fetch.
  useEffect(() => {
    if (!isAuthenticated) return;
    if (initialMountRef.current) {
      initialMountRef.current = false;
      void fetchDocs(searchTerm);
      return;
    }
    const handler = setTimeout(() => {
      void fetchDocs(searchTerm);
    }, 250);
    return () => clearTimeout(handler);
  }, [searchTerm, refreshTrigger, fetchDocs, isAuthenticated]);

  // e.g. the API is still loading its models after a restart: try again shortly.
  useEffect(() => {
    if (!errorMsg || !isAuthenticated) return;
    const retry = setTimeout(() => void fetchDocs(searchTerm), 5000);
    return () => clearTimeout(retry);
  }, [errorMsg, isAuthenticated, searchTerm, fetchDocs]);

  useEffect(() => {
    const hasUnfinished = documents.some((d) => d.status === 'pending' || d.status === 'processing');
    if (!hasUnfinished) return;
    const interval = setInterval(() => void fetchDocs(searchTerm), 2500);
    return () => clearInterval(interval);
  }, [documents, searchTerm, fetchDocs]);

  const handleDelete = async (e: React.MouseEvent, doc: DocumentRead) => {
    e.stopPropagation();
    if (!window.confirm(`Delete '${doc.filename}' permanently?`)) return;
    setDeletingId(doc.id);
    setErrorMsg(null);
    try {
      await deleteDocument(doc.id);
      await fetchDocs(searchTerm);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to delete document.');
    } finally {
      setDeletingId(null);
    }
  };

  const readyCount = documents.filter((d) => d.status === 'completed').length;
  const processingCount = documents.filter((d) => d.status === 'pending' || d.status === 'processing').length;

  return (
    <aside
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        backgroundColor: 'var(--bg-surface)',
        borderRight: '1px solid var(--border-subtle)',
        overflow: 'hidden',
      }}
    >
      <div
        style={{
          padding: '10px 12px',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontWeight: 600, fontSize: '12px', letterSpacing: '0.03em', textTransform: 'uppercase' }}>
            Documents
          </span>
          <span
            className="font-mono tabular-nums"
            style={{ fontSize: '11px', padding: '1px 6px', borderRadius: '10px', backgroundColor: 'var(--bg-hover)', color: 'var(--text-secondary)' }}
          >
            {documents.length}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
          <button
            type="button"
            className="btn btn-primary"
            onClick={onOpenUpload}
            style={{ padding: '4px 8px', fontSize: '11px', height: '26px' }}
          >
            <Plus size={12} />
            <span>Upload</span>
          </button>
          {onCollapse && (
            <button
              type="button"
              className="btn btn-ghost"
              onClick={onCollapse}
              style={{ padding: '4px', height: '26px', width: '26px' }}
              title="Collapse Document Navigator"
            >
              <PanelLeftClose size={13} />
            </button>
          )}
        </div>
      </div>

      <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border-subtle)' }}>
        <div style={{ position: 'relative' }}>
          <Search size={13} color="var(--text-disabled)" style={{ position: 'absolute', left: '8px', top: '8px' }} />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search filename..."
            style={{ width: '100%', paddingLeft: '28px', paddingRight: searchTerm ? '26px' : '8px', fontSize: '12px', height: '28px' }}
          />
          {searchTerm && (
            <button
              type="button"
              onClick={() => setSearchTerm('')}
              aria-label="Clear search"
              style={{ position: 'absolute', right: '6px', top: '6px', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
            >
              <X size={14} />
            </button>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '6px' }}>
          <span>{readyCount} indexed {processingCount > 0 && `• ${processingCount} processing`}</span>
          <button
            type="button"
            onClick={() => void fetchDocs(searchTerm)}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '3px', padding: '2px' }}
            title="Refresh list"
          >
            <RefreshCw size={10} className={loading ? 'animate-spin' : ''} />
            <span>Sync</span>
          </button>
        </div>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: '4px 0' }}>
        {errorMsg && (
          <div style={{ padding: '10px 12px', color: 'var(--color-rose)', fontSize: '11.5px' }}>{errorMsg}</div>
        )}

        {documents.length === 0 && !loading && (
          <div style={{ padding: '24px 16px', textAlign: 'center', color: 'var(--text-disabled)', fontSize: '12px' }}>
            {searchTerm ? 'No matching documents found.' : 'No documents uploaded yet.'}
          </div>
        )}

        {documents.map((doc) => {
          const isSelected = doc.id === selectedDocId;
          const badgeLabel =
            doc.status === 'processing' && doc.progress_stage
              ? doc.progress_stage.replace(/_/g, ' ')
              : doc.status;

          return (
            <div
              key={doc.id}
              onClick={() => onSelectDocument(doc)}
              style={{
                padding: '8px 12px',
                borderBottom: '1px solid var(--border-subtle)',
                backgroundColor: isSelected ? 'var(--bg-hover)' : 'transparent',
                borderLeft: isSelected ? '2px solid var(--color-primary)' : '2px solid transparent',
                cursor: 'pointer',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', marginBottom: '4px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0 }}>
                  <FileText size={13} color={isSelected ? 'var(--color-primary)' : 'var(--text-muted)'} style={{ flexShrink: 0 }} />
                  <span
                    style={{
                      fontSize: '12px',
                      fontWeight: isSelected ? 600 : 500,
                      color: isSelected ? 'var(--text-primary)' : 'var(--text-secondary)',
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                    }}
                    title={doc.filename}
                  >
                    {doc.filename}
                  </span>
                </div>
                <StatusBadge
                  status={doc.status}
                  label={badgeLabel}
                  hasWarning={Boolean(doc.error_message)}
                  style={{ flexShrink: 0, fontSize: '10px' }}
                />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-muted)' }}>
                <span className="font-mono tabular-nums">
                  {doc.chunk_count} chunks • {(doc.file_size / 1024).toFixed(0)} KB
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span className="font-mono tabular-nums" style={{ fontSize: '10px' }}>
                    {new Date(doc.upload_time).toLocaleDateString([], { month: 'short', day: 'numeric' })}
                  </span>
                  <button
                    type="button"
                    onClick={(e) => void handleDelete(e, doc)}
                    disabled={deletingId === doc.id}
                    aria-label={`Delete ${doc.filename}`}
                    title="Delete document"
                    style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', display: 'flex', padding: '2px' }}
                  >
                    <Trash2 size={11} />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </aside>
  );
};
