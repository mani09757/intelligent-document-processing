import React, { useState, useEffect } from 'react';
import {
  getDocumentChunks,
  getDocumentPages,
  reprocessDocument,
  summarizeDocument,
  type DocumentPagesResponse,
} from '../../api/documents';
import { getUserVectors, getUserLogs, type SystemLogEvent } from '../../api/system';
import type { DocumentChunkRead, DocumentRead } from '../../api/types';
import { PDFViewer } from './PDFViewer';
import { StatusBadge } from '../common/StatusBadge';
import { DocumentMetadataTab } from './DocumentMetadataTab';
import { DocumentChunksTab } from './DocumentChunksTab';
import { DocumentOcrTab, DocumentLogsTab } from './DocumentLogsOcrTabs';
import {
  FileText,
  Copy,
  Check,
  Sparkles,
  Layers,
  AlertTriangle,
  BookOpen,
  Info,
  ScanText,
  Terminal,
} from 'lucide-react';

export type InspectorTab = 'extracted' | 'metadata' | 'chunks' | 'ocr' | 'logs';

interface DocumentInspectorProps {
  documentSummary: DocumentRead | null;
  onRefreshList: () => void;
  currentPage: number;
  onPageChange: (page: number) => void;
  activeTab: InspectorTab;
  onTabChange: (tab: InspectorTab) => void;
}

export const DocumentInspector: React.FC<DocumentInspectorProps> = ({
  documentSummary,
  onRefreshList,
  currentPage,
  onPageChange,
  activeTab,
  onTabChange,
}) => {
  const [chunks, setChunks] = useState<DocumentChunkRead[]>([]);
  const [pagesData, setPagesData] = useState<DocumentPagesResponse | null>(null);
  const [docVectorCount, setDocVectorCount] = useState<number | null>(null);
  const [docLogs, setDocLogs] = useState<SystemLogEvent[]>([]);
  const [pdfNumPages, setPdfNumPages] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState(false);
  const [copiedPageText, setCopiedPageText] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [summaryText, setSummaryText] = useState<string | null>(null);
  const [summaryExpanded, setSummaryExpanded] = useState(false);

  useEffect(() => {
    if (!documentSummary) return;

    let isMounted = true;
    const loadDoc = async () => {
      setLoading(true);
      setErrorMsg(null);
      setSummaryText(documentSummary.summary || null);

      const [detRes, pagesRes, vecRes, logRes] = await Promise.allSettled([
        getDocumentChunks(documentSummary.id),
        getDocumentPages(documentSummary.id),
        getUserVectors(documentSummary.id),
        getUserLogs(documentSummary.id),
      ]);

      if (!isMounted) return;
      if (detRes.status === 'fulfilled') {
        setChunks(detRes.value.chunks);
      } else {
        setChunks([]);
        setErrorMsg(detRes.reason instanceof Error ? detRes.reason.message : 'Failed to load chunks');
      }
      if (pagesRes.status === 'fulfilled') {
        setPagesData(pagesRes.value);
        setPdfNumPages(pagesRes.value.page_count);
      }
      if (vecRes.status === 'fulfilled') {
        setDocVectorCount(vecRes.value.user_vector_count);
      }
      if (logRes.status === 'fulfilled') {
        setDocLogs(logRes.value.events);
      }
      setLoading(false);
    };

    void loadDoc();
    return () => {
      isMounted = false;
    };
  }, [documentSummary]);

  const handleCopyId = () => {
    if (!documentSummary) return;
    navigator.clipboard.writeText(documentSummary.id);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 1500);
  };

  const handleRetry = async () => {
    if (!documentSummary) return;
    setRetrying(true);
    setErrorMsg(null);
    try {
      await reprocessDocument(documentSummary.id);
      onRefreshList();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not restart processing');
    } finally {
      setRetrying(false);
    }
  };

  const handleSummarize = async () => {
    if (!documentSummary) return;
    setSummarizing(true);
    setErrorMsg(null);
    try {
      const res = await summarizeDocument(documentSummary.id, true);
      setSummaryText(res.summary);
      onRefreshList();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Summarization failed');
    } finally {
      setSummarizing(false);
    }
  };

  if (!documentSummary) {
    return (
      <div
        style={{
          height: '100%',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--text-secondary)',
          backgroundColor: 'var(--bg-canvas)',
          padding: '24px',
          textAlign: 'center',
        }}
      >
        <BookOpen size={36} color="var(--color-primary)" style={{ marginBottom: '12px', opacity: 0.6 }} />
        <div style={{ fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)' }}>
          Select a Document to Inspect
        </div>
        <div style={{ fontSize: '12.5px', marginTop: '6px', maxWidth: '340px' }}>
          Choose a PDF from the left list to view the original PDF, synced extracted page text,
          metadata, chunks, OCR diagnostics, and processing logs.
        </div>
      </div>
    );
  }

  const activePageObj = pagesData?.pages.find((p) => p.page_number === currentPage);
  const pageCountDisplay = pdfNumPages ?? pagesData?.page_count ?? null;

  const handleCopyPageText = () => {
    if (!activePageObj?.text) return;
    navigator.clipboard.writeText(activePageObj.text);
    setCopiedPageText(true);
    setTimeout(() => setCopiedPageText(false), 1500);
  };

  const tabs: Array<{ id: InspectorTab; label: string; icon: React.FC<{ size?: number }> }> = [
    { id: 'extracted', label: 'Extracted Text', icon: BookOpen },
    { id: 'metadata', label: 'Metadata', icon: Info },
    { id: 'chunks', label: `Chunks (${chunks.length})`, icon: Layers },
    { id: 'ocr', label: 'OCR Results', icon: ScanText },
    { id: 'logs', label: 'Processing Logs', icon: Terminal },
  ];

  const statusLabel =
    documentSummary.status === 'completed' && documentSummary.error_message
      ? 'Completed w/ Warnings'
      : documentSummary.status;

  return (
    <div
      style={{
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        backgroundColor: 'var(--bg-canvas)',
        overflow: 'hidden',
      }}
    >
      {/* Top Document Information & Metrics Header */}
      <div
        style={{
          padding: '12px 16px',
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
            <FileText size={18} color="var(--color-primary)" style={{ flexShrink: 0 }} />
            <h2
              style={{
                fontSize: '14px',
                fontWeight: 600,
                color: 'var(--text-primary)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}
              title={documentSummary.filename}
            >
              {documentSummary.filename}
            </h2>
            <StatusBadge
              status={documentSummary.status}
              label={statusLabel}
              hasWarning={Boolean(documentSummary.error_message)}
            />
          </div>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleSummarize}
            disabled={summarizing || documentSummary.status !== 'completed'}
            style={{ padding: '5px 10px', fontSize: '12px' }}
          >
            <Sparkles size={13} color="var(--color-primary)" />
            <span>{summarizing ? 'Summarizing...' : summaryText ? 'Refresh Summary' : 'Summarize'}</span>
          </button>
        </div>

        {/* Genuine Document-Specific Metrics Strip */}
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: '14px',
            marginTop: '8px',
            fontSize: '11.5px',
            color: 'var(--text-secondary)',
          }}
        >
          <span>
            Pages: <strong style={{ color: 'var(--text-primary)' }}>{pageCountDisplay ?? '—'}</strong>
          </span>
          <span>
            Size:{' '}
            <strong style={{ color: 'var(--text-primary)' }}>
              {(documentSummary.file_size / 1024).toFixed(1)} KB
            </strong>
          </span>
          <span>
            Chunks: <strong style={{ color: 'var(--text-primary)' }}>{documentSummary.chunk_count}</strong>
          </span>
          <span>
            Doc Vectors:{' '}
            <strong style={{ color: 'var(--text-primary)' }}>
              {docVectorCount !== null ? docVectorCount : '—'}
            </strong>
          </span>
          <span>
            Embedder: <strong className="font-mono">all-MiniLM-L6-v2</strong>
          </span>
          <span>
            Index:{' '}
            <strong style={{ color: docVectorCount ? 'var(--color-emerald)' : 'var(--text-secondary)' }}>
              {docVectorCount && docVectorCount > 0 ? 'FAISS Indexed' : documentSummary.status}
            </strong>
          </span>
          <button
            type="button"
            onClick={handleCopyId}
            style={{
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              color: 'var(--text-secondary)',
              fontSize: '11px',
            }}
            title="Copy full document UUID"
          >
            <span className="font-mono">{documentSummary.id.slice(0, 8)}</span>
            {copiedId ? <Check size={11} color="var(--color-emerald)" /> : <Copy size={11} />}
          </button>
        </div>

        {/* Partial extraction warning banner */}
        {documentSummary.error_message && (
          <div className="callout callout-warn" style={{ marginTop: '8px', padding: '6px 10px' }}>
            <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: '1px' }} />
            <span>{documentSummary.error_message}</span>
            {documentSummary.status === 'failed' && (
              <button
                type="button"
                className="btn btn-secondary"
                style={{ marginLeft: 'auto', padding: '2px 10px', fontSize: '12px' }}
                disabled={retrying}
                onClick={handleRetry}
              >
                {retrying ? 'Retrying…' : 'Retry processing'}
              </button>
            )}
          </div>
        )}

        {/* Expandable Summary Section (saves vertical workspace height by default) */}
        {summaryText && (
          <div
            style={{
              marginTop: '8px',
              borderRadius: '10px',
              backgroundColor: 'var(--bg-subtle)',
              border: '1px solid var(--border-subtle)',
              fontSize: '12.5px',
              color: 'var(--text-primary)',
            }}
          >
            <button
              type="button"
              onClick={() => setSummaryExpanded((prev) => !prev)}
              style={{
                width: '100%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '6px 10px',
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                fontSize: '12px',
                fontWeight: 600,
                color: 'var(--text-primary)',
              }}
            >
              <span>Executive Summary</span>
              <span style={{ fontSize: '11px', color: 'var(--text-secondary)', fontWeight: 500 }}>
                {summaryExpanded ? 'Hide' : 'Expand'}
              </span>
            </button>
            {summaryExpanded && (
              <div style={{ padding: '0 10px 10px', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                {summaryText}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Workspace Tabs */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '4px',
          padding: '0 16px',
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => onTabChange(tab.id)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '9px 12px',
                background: 'none',
                border: 'none',
                borderBottom: active ? '2px solid var(--color-primary)' : '2px solid transparent',
                color: active ? 'var(--color-primary)' : 'var(--text-secondary)',
                fontWeight: active ? 600 : 500,
                fontSize: '12.5px',
                cursor: 'pointer',
              }}
            >
              <Icon size={14} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {errorMsg && (
        <div className="callout callout-warn" style={{ margin: '10px 16px 0' }}>
          <AlertTriangle size={14} />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Tab Content */}
      <div style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
        {/* TAB 1: Extracted Text (Split PDF Viewer + Synced Page Text) */}
        {activeTab === 'extracted' && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', flex: 1, overflow: 'hidden' }}>
            <PDFViewer
              documentId={documentSummary.id}
              filename={documentSummary.filename}
              currentPage={currentPage}
              onPageChange={onPageChange}
              onNumPagesLoaded={setPdfNumPages}
            />

            {/* Synced Extracted Content Panel */}
            <div style={{ display: 'flex', flexDirection: 'column', height: '100%', backgroundColor: 'var(--bg-surface)', overflow: 'hidden' }}>
              <div
                style={{
                  padding: '8px 14px',
                  borderBottom: '1px solid var(--border-subtle)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span style={{ fontWeight: 600, fontSize: '12.5px' }}>
                    Page {currentPage} Extracted Content
                  </span>
                  {activePageObj && (
                    <span className="badge badge-neutral">
                      {activePageObj.ocr_used ? 'OCR' : 'Native PDF text'}
                    </span>
                  )}
                </div>

                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ padding: '4px 8px', fontSize: '11px' }}
                  onClick={handleCopyPageText}
                  disabled={!activePageObj?.text}
                >
                  {copiedPageText ? <Check size={12} color="var(--color-emerald)" /> : <Copy size={12} />}
                  <span>{copiedPageText ? 'Copied' : 'Copy Page Text'}</span>
                </button>
              </div>

              <div style={{ flex: 1, overflowY: 'auto', padding: '16px' }}>
                {loading && !pagesData ? (
                  <div style={{ color: 'var(--text-secondary)', fontSize: '12px' }}>
                    Extracting page text...
                  </div>
                ) : activePageObj?.text ? (
                  <pre
                    style={{
                      fontFamily: 'var(--font-sans)',
                      fontSize: '13px',
                      lineHeight: 1.65,
                      color: 'var(--text-primary)',
                      whiteSpace: 'pre-wrap',
                      wordBreak: 'break-word',
                    }}
                  >
                    {activePageObj.text}
                  </pre>
                ) : (
                  <div className="callout">
                    <Info size={14} />
                    <span>No extractable native text on page {currentPage}.</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {activeTab === 'metadata' && (
          <DocumentMetadataTab
            documentSummary={documentSummary}
            pageCountDisplay={pageCountDisplay}
            statusLabel={statusLabel}
            docVectorCount={docVectorCount}
          />
        )}

        {activeTab === 'chunks' && (
          <DocumentChunksTab
            key={documentSummary.id}
            chunks={chunks}
            docVectorCount={docVectorCount}
          />
        )}

        {activeTab === 'ocr' && <DocumentOcrTab pagesData={pagesData} />}

        {activeTab === 'logs' && <DocumentLogsTab docLogs={docLogs} />}
      </div>
    </div>
  );
};
