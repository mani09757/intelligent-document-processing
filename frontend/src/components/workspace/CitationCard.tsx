import React, { useState } from 'react';
import type { SourceChunk } from '../../api/types';
import { ChevronDown, ChevronRight, FileText, Hash, ExternalLink } from 'lucide-react';

interface CitationCardProps {
  citation: SourceChunk;
  index: number;
  onNavigate?: (documentId: string, pageNumber: number) => void;
}

export const CitationCard: React.FC<CitationCardProps> = ({ citation, index, onNavigate }) => {
  const [expanded, setExpanded] = useState(false);

  const score = citation.score;
  const scoreColor =
    score >= 0.4
      ? 'var(--color-emerald)'
      : score >= 0.2
      ? 'var(--color-amber)'
      : 'var(--text-secondary)';

  return (
    <div
      style={{
        backgroundColor: 'var(--bg-surface)',
        border: '1px solid var(--border-subtle)',
        borderRadius: '10px',
        overflow: 'hidden',
        fontSize: '12px',
      }}
    >
      <div
        onClick={() => setExpanded(!expanded)}
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '8px 10px',
          backgroundColor: 'var(--bg-subtle)',
          cursor: 'pointer',
          userSelect: 'none',
          gap: '8px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0, flex: 1 }}>
          <span style={{ color: 'var(--text-secondary)', display: 'flex' }}>
            {expanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
          </span>

          <span
            className="font-mono tabular-nums"
            style={{
              color: 'var(--color-primary)',
              fontWeight: 700,
              fontSize: '11px',
            }}
          >
            [S{index + 1}]
          </span>

          <FileText size={12} color="var(--text-secondary)" style={{ flexShrink: 0 }} />

          <span
            style={{
              color: 'var(--text-primary)',
              fontWeight: 500,
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
            }}
            title={citation.filename}
          >
            {citation.filename}
          </span>

          <span
            className="font-mono tabular-nums"
            style={{
              backgroundColor: 'var(--color-primary-subtle)',
              color: 'var(--color-primary)',
              padding: '1px 6px',
              borderRadius: '4px',
              fontSize: '11px',
              fontWeight: 600,
              flexShrink: 0,
            }}
          >
            p.{citation.page_number}
          </span>

          <span
            className="font-mono tabular-nums"
            style={{
              color: 'var(--text-secondary)',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '2px',
              fontSize: '11px',
              flexShrink: 0,
            }}
          >
            <Hash size={10} />
            {citation.chunk_index}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
          {onNavigate && (
            <button
              type="button"
              className="btn btn-secondary"
              style={{ padding: '2px 7px', fontSize: '11px' }}
              onClick={(e) => {
                e.stopPropagation();
                onNavigate(citation.document_id, citation.page_number);
              }}
              title={`Jump to page ${citation.page_number}`}
            >
              <ExternalLink size={11} />
              <span>View p.{citation.page_number}</span>
            </button>
          )}

          <span
            className="font-mono tabular-nums"
            title="Cosine similarity between the question and this passage (0 = found by keyword search only). Not a probability that the answer is correct."
            style={{
              padding: '2px 6px',
              borderRadius: '4px',
              backgroundColor: 'var(--bg-surface)',
              border: '1px solid var(--border-subtle)',
              color: scoreColor,
              fontSize: '11px',
              fontWeight: 600,
            }}
          >
            {score > 0 ? `Similarity ${score.toFixed(2)}` : 'Keyword match'}
          </span>
        </div>
      </div>

      {!expanded && (
        <div
          style={{
            padding: '6px 10px',
            fontSize: '11.5px',
            color: 'var(--text-secondary)',
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            borderTop: '1px solid var(--border-subtle)',
          }}
        >
          {citation.text}
        </div>
      )}

      {expanded && (
        <div
          className="font-mono"
          style={{
            padding: '10px 12px',
            fontSize: '11.5px',
            lineHeight: 1.55,
            color: 'var(--text-primary)',
            borderTop: '1px solid var(--border-subtle)',
            backgroundColor: 'var(--bg-surface)',
            whiteSpace: 'pre-wrap',
            wordBreak: 'break-word',
            maxHeight: '180px',
            overflowY: 'auto',
          }}
        >
          {citation.text}
        </div>
      )}
    </div>
  );
};
