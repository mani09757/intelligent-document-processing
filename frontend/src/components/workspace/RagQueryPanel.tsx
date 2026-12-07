import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { DocumentRead } from '../../api/types';
import { useRagQuery } from '../../hooks/useRagQuery';
import { TimingBar } from './TimingBar';
import { CitationCard } from './CitationCard';
import {
  Send,
  Sliders,
  AlertCircle,
  FileText,
  Clock,
  Sparkles,
  Layers,
  PanelRightClose,
  Copy,
  Check,
  Trash2,
  CheckCircle2,
  ArrowRight,
  ChevronDown,
  ChevronRight,
  Square,
} from 'lucide-react';

interface RagQueryPanelProps {
  selectedDoc: DocumentRead | null;
  onQueryComplete: (
    latencyMs: number,
    modelUsed: string,
    question?: string,
    totalMs?: number,
    timing?: Record<string, number | undefined>
  ) => void;
  onCollapse?: () => void;
  onNavigateCitation?: (documentId: string, pageNumber: number) => void;
}

export const RagQueryPanel: React.FC<RagQueryPanelProps> = ({
  selectedDoc,
  onQueryComplete,
  onCollapse,
  onNavigateCitation,
}) => {
  const {
    question,
    setQuestion,
    scopeToDoc,
    setScopeToDoc,
    topK,
    setTopK,
    loading,
    streamingText,
    streamSources,
    streamMode,
    ttftMs,
    errorMsg,
    queryResponse,
    elapsedSeconds,
    handleAsk,
    handleStop,
    resetQuery,
  } = useRagQuery({ selectedDoc, onQueryComplete });

  const [copiedAnswer, setCopiedAnswer] = useState(false);
  const [showPipeline, setShowPipeline] = useState(false);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      void handleAsk();
    }
  };

  const handleCopyAnswer = () => {
    const textToCopy = queryResponse?.answer || streamingText;
    if (!textToCopy) return;
    navigator.clipboard.writeText(textToCopy);
    setCopiedAnswer(true);
    setTimeout(() => setCopiedAnswer(false), 1500);
  };

  const displayedAnswer = queryResponse?.answer ?? streamingText;
  const displayedSources = queryResponse?.sources ?? streamSources;
  const timing = queryResponse?.timing_breakdown;
  const noEvidence = Boolean(
    queryResponse && queryResponse.retrieved_chunks_count === 0 && queryResponse.sources.length === 0
  );
  const llmSkipped = Boolean(
    queryResponse && (timing?.inference_time_seconds ?? timing?.inference ?? 0) === 0
  );

  const stages = [
    { name: 'Query', time: null, status: queryResponse ? 'done' : loading ? 'running' : 'pending' },
    { name: 'Embed', time: timing?.embedding_time_seconds ?? timing?.embedding, status: queryResponse ? 'done' : loading ? 'running' : 'pending' },
    { name: 'Hybrid Search', time: timing?.retrieval_time_seconds ?? timing?.retrieval, status: queryResponse ? (noEvidence ? 'no_evidence' : 'done') : loading ? 'running' : 'pending' },
    { name: 'Context', time: timing?.context_construction_time_seconds ?? timing?.context, status: queryResponse ? (noEvidence ? 'skipped' : 'done') : 'pending' },
    { name: 'Synthesis', time: timing?.inference_time_seconds ?? timing?.inference, status: queryResponse ? (llmSkipped ? 'skipped' : 'done') : loading && streamMode === 'generative' ? 'running' : 'pending' },
  ];

  return (
    <aside
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        backgroundColor: 'var(--bg-surface)',
        borderLeft: '1px solid var(--border-subtle)',
        overflow: 'hidden',
      }}
    >
      <div
        style={{
          padding: '10px 14px',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
          <Sparkles size={15} color="var(--text-primary)" />
          <span style={{ fontWeight: 600, fontSize: '13.5px', color: 'var(--text-primary)' }}>AI Assistant</span>
          {timing?.cache_hit === 1.0 && <span className="badge badge-ready">Cached</span>}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          {loading && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '11.5px', color: 'var(--text-secondary)' }}>
              <Clock size={12} />
              <span className="font-mono tabular-nums">{elapsedSeconds.toFixed(1)}s</span>
            </div>
          )}
          {(queryResponse || streamingText) && !loading && (
            <button type="button" className="btn btn-ghost" onClick={resetQuery} style={{ padding: '4px 6px' }} title="Clear answer">
              <Trash2 size={13} />
            </button>
          )}
          {onCollapse && (
            <button type="button" className="btn btn-ghost" onClick={onCollapse} style={{ padding: '4px 6px' }} title="Collapse AI Assistant">
              <PanelRightClose size={14} />
            </button>
          )}
        </div>
      </div>

      <div
        style={{
          padding: '12px 14px',
          borderBottom: '1px solid var(--border-subtle)',
          backgroundColor: 'var(--bg-subtle)',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0 }}>
            <FileText size={13} color="var(--text-secondary)" />
            {selectedDoc ? (
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={scopeToDoc}
                  onChange={(e) => setScopeToDoc(e.target.checked)}
                  style={{ accentColor: 'var(--color-ink)' }}
                />
                <span
                  style={{
                    maxWidth: '165px',
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    fontWeight: 500,
                    color: scopeToDoc ? 'var(--text-primary)' : 'var(--text-secondary)',
                  }}
                  title={selectedDoc.filename}
                >
                  {selectedDoc.filename}
                </span>
              </label>
            ) : (
              <span style={{ color: 'var(--text-secondary)' }}>All documents</span>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }} title="Retrieved chunks count">
            <Sliders size={12} color="var(--text-secondary)" />
            <span style={{ color: 'var(--text-secondary)' }}>k={topK}</span>
            <input
              type="range"
              min={1}
              max={10}
              value={topK}
              onChange={(e) => setTopK(parseInt(e.target.value, 10))}
              style={{ width: '48px', accentColor: 'var(--color-ink)' }}
            />
          </div>
        </div>

        <textarea
          rows={2}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask anything about this document... (Ctrl+Enter)"
          style={{ width: '100%', resize: 'none', fontSize: '13px' }}
        />

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
            {ttftMs !== null ? `TTFT ${ttftMs} ms` : 'Ctrl+Enter to ask'}
          </span>

          {loading ? (
            <button type="button" className="btn btn-secondary" onClick={handleStop} style={{ padding: '5px 12px', fontSize: '12px' }}>
              <Square size={11} />
              <span>Stop</span>
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void handleAsk()}
              disabled={!question.trim()}
              style={{ padding: '5px 14px', fontSize: '12.5px' }}
            >
              <Send size={12} />
              <span>Ask</span>
            </button>
          )}
        </div>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: '14px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {errorMsg && (
          <div className="callout callout-warn">
            <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{errorMsg}</span>
          </div>
        )}

        {!displayedAnswer && !loading && (
          <div style={{ padding: '36px 14px', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '13px' }}>
            Ask a factual, conceptual, or page-specific question to get cited answers grounded in your documents.
          </div>
        )}

        {(displayedAnswer || loading) && (
          <div className="panel" style={{ padding: '14px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
              <span className="kpi-label">Answer</span>
              {displayedAnswer && (
                <button type="button" className="btn btn-ghost" style={{ padding: '2px 8px', fontSize: '11.5px' }} onClick={handleCopyAnswer}>
                  {copiedAnswer ? <Check size={12} color="var(--color-emerald)" /> : <Copy size={12} />}
                  <span>{copiedAnswer ? 'Copied' : 'Copy'}</span>
                </button>
              )}
            </div>

            <div style={{ fontSize: '13.5px', lineHeight: 1.65, color: 'var(--text-primary)' }}>
              {displayedAnswer ? (
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{displayedAnswer}</ReactMarkdown>
              ) : (
                <span style={{ color: 'var(--text-secondary)' }}>Searching document context...</span>
              )}
            </div>

            {displayedSources.length > 0 && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginTop: '12px', paddingTop: '10px', borderTop: '1px solid var(--border-subtle)' }}>
                {displayedSources.map((src, idx) => (
                  <button
                    key={`chip-${src.document_id}-${src.chunk_index}-${idx}`}
                    type="button"
                    onClick={() => onNavigateCitation?.(src.document_id, src.page_number)}
                    className="btn btn-secondary"
                    style={{ padding: '3px 10px', fontSize: '11.5px', backgroundColor: 'var(--bg-subtle)' }}
                  >
                    <span>S{idx + 1}</span>
                    <span style={{ color: 'var(--text-secondary)' }}>p.{src.page_number}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {queryResponse && (
          <div className="panel" style={{ padding: '10px 12px', backgroundColor: 'var(--bg-subtle)' }}>
            <button
              type="button"
              onClick={() => setShowPipeline((p) => !p)}
              style={{
                width: '100%',
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                fontSize: '12px',
                fontWeight: 600,
                color: 'var(--text-secondary)',
              }}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                {showPipeline ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                Pipeline Trace ({queryResponse.processing_time_seconds}s)
              </span>
              <span className="font-mono" style={{ fontSize: '11px', fontWeight: 400 }}>{queryResponse.model_used}</span>
            </button>

            {showPipeline && (
              <div style={{ marginTop: '10px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '4px' }}>
                  {stages.map((st, idx) => (
                    <React.Fragment key={st.name}>
                      <div
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          padding: '3px 8px',
                          borderRadius: '999px',
                          fontSize: '11px',
                          backgroundColor: st.status === 'done' ? 'var(--bg-surface)' : 'transparent',
                          border: `1px solid ${st.status === 'done' ? 'var(--border-subtle)' : 'transparent'}`,
                          color: st.status === 'skipped' ? 'var(--text-muted)' : 'var(--text-primary)',
                        }}
                      >
                        {st.status === 'done' ? (
                          <CheckCircle2 size={11} color="var(--color-emerald)" />
                        ) : st.status === 'no_evidence' ? (
                          <AlertCircle size={11} color="var(--color-amber)" />
                        ) : (
                          <Clock size={11} color="var(--text-muted)" />
                        )}
                        <span>{st.name}</span>
                        {st.status === 'skipped' && <span style={{ color: 'var(--text-muted)' }}>(skipped)</span>}
                        {st.status !== 'skipped' && typeof st.time === 'number' && (
                          <span className="font-mono" style={{ fontSize: '10px', color: 'var(--text-secondary)' }}>
                            {(st.time * 1000).toFixed(0)}ms
                          </span>
                        )}
                      </div>
                      {idx < stages.length - 1 && <ArrowRight size={10} color="var(--text-muted)" />}
                    </React.Fragment>
                  ))}
                </div>

                {queryResponse.timing_breakdown && (
                  <TimingBar timing={queryResponse.timing_breakdown} totalSeconds={queryResponse.processing_time_seconds} />
                )}
              </div>
            )}
          </div>
        )}

        {displayedSources.length > 0 && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '8px' }}>
              <Layers size={13} color="var(--text-secondary)" />
              <span className="kpi-label">Retrieved Evidence ({displayedSources.length})</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              {displayedSources.map((src, idx) => (
                <CitationCard
                  key={`${src.document_id}-${src.chunk_index}-${idx}`}
                  citation={src}
                  index={idx}
                  onNavigate={onNavigateCitation}
                />
              ))}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
};
