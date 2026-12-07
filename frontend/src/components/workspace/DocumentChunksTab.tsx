import React, { useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { DocumentChunkRead } from '../../api/types';

interface DocumentChunksTabProps {
  chunks: DocumentChunkRead[];
  docVectorCount: number | null;
}

const CHUNKS_PER_PAGE = 25;

export const DocumentChunksTab: React.FC<DocumentChunksTabProps> = ({
  chunks,
  docVectorCount,
}) => {
  const [chunkFilter, setChunkFilter] = useState('');
  const [chunkPage, setChunkPage] = useState(1);

  const filteredChunks = chunkFilter.trim()
    ? chunks.filter(
        (c) =>
          c.text_content.toLowerCase().includes(chunkFilter.toLowerCase()) ||
          c.page_number.toString() === chunkFilter.trim()
      )
    : chunks;

  const totalChunkPages = Math.max(1, Math.ceil(filteredChunks.length / CHUNKS_PER_PAGE));
  const safePage = Math.min(chunkPage, totalChunkPages);
  const pagedChunks = filteredChunks.slice(
    (safePage - 1) * CHUNKS_PER_PAGE,
    safePage * CHUNKS_PER_PAGE
  );

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', padding: '16px', gap: '12px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
        <input
          type="text"
          value={chunkFilter}
          onChange={(e) => {
            setChunkFilter(e.target.value);
            setChunkPage(1);
          }}
          placeholder="Filter chunks by text or page number..."
          style={{ width: '280px', fontSize: '12px' }}
        />
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '12px' }}>
          <span style={{ color: 'var(--text-secondary)' }}>
            Page {safePage} of {totalChunkPages} ({filteredChunks.length} chunks)
          </span>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 8px' }}
            disabled={safePage <= 1}
            onClick={() => setChunkPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft size={14} />
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 8px' }}
            disabled={safePage >= totalChunkPages}
            onClick={() => setChunkPage((p) => Math.min(totalChunkPages, p + 1))}
          >
            <ChevronRight size={14} />
          </button>
        </div>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {pagedChunks.map((chunk) => (
          <div key={chunk.id} className="panel" style={{ padding: '10px 14px' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                marginBottom: '6px',
                fontSize: '11.5px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span className="font-mono" style={{ fontWeight: 600, color: 'var(--color-primary)' }}>
                  Chunk #{chunk.chunk_index}
                </span>
                <span className="badge badge-neutral">Page {chunk.page_number}</span>
                <span className="font-mono" style={{ color: 'var(--text-secondary)' }}>
                  {chunk.char_count} chars
                </span>
              </div>
              <span className="badge badge-ready">
                {docVectorCount && docVectorCount > 0 ? 'Embedded' : 'Stored'}
              </span>
            </div>
            <div
              className="font-mono"
              style={{
                fontSize: '11.5px',
                lineHeight: 1.5,
                color: 'var(--text-primary)',
                whiteSpace: 'pre-wrap',
              }}
            >
              {chunk.text_content}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
