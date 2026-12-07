import React from 'react';
import { Info } from 'lucide-react';
import type { DocumentPagesResponse } from '../../api/documents';
import type { SystemLogEvent } from '../../api/system';
import { StatusBadge } from '../common/StatusBadge';

interface DocumentOcrTabProps {
  pagesData: DocumentPagesResponse | null;
}

export const DocumentOcrTab: React.FC<DocumentOcrTabProps> = ({ pagesData }) => {
  const ocrPages = pagesData?.pages.filter((p) => p.ocr_used) || [];

  return (
    <div style={{ flex: 1, overflowY: 'auto', padding: '16px' }}>
      <div className="panel" style={{ padding: '16px', marginBottom: '12px' }}>
        <div style={{ fontWeight: 600, fontSize: '13px', marginBottom: '6px' }}>
          Extraction &amp; OCR Summary
        </div>
        <div style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>
          Extraction Engine:{' '}
          <strong style={{ color: 'var(--text-primary)' }}>
            PyMuPDF + Tesseract
          </strong>
          {' • '}
          OCR Used:{' '}
          <strong style={{ color: 'var(--text-primary)' }}>
            {pagesData && pagesData.ocr_pages_count > 0 ? `Yes (${pagesData.ocr_pages_count} pages)` : 'No (native PDF text)'}
          </strong>
          {' • '}
          OCR Pages: <strong style={{ color: 'var(--text-primary)' }}>{ocrPages.length}</strong>
        </div>
      </div>

      {ocrPages.length === 0 ? (
        <div className="callout">
          <Info size={14} />
          <span>
            This document was extracted using native PDF text layers. Local Tesseract OCR was not required
            (and OCR confidence values are not fabricated for digital PDFs).
          </span>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {ocrPages.map((p) => (
            <div key={p.page_number} className="panel" style={{ padding: '12px' }}>
              <div style={{ fontWeight: 600, fontSize: '12px', marginBottom: '6px' }}>
                Page {p.page_number} (Tesseract OCR • {p.text.length} chars)
              </div>
              <pre style={{ fontSize: '12px', whiteSpace: 'pre-wrap', color: 'var(--text-primary)' }}>
                {p.text}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

interface DocumentLogsTabProps {
  docLogs: SystemLogEvent[];
}

export const DocumentLogsTab: React.FC<DocumentLogsTabProps> = ({ docLogs }) => (
  <div style={{ flex: 1, overflowY: 'auto', padding: '16px' }}>
    {docLogs.length === 0 ? (
      <div className="callout">
        <Info size={14} />
        <span>No recorded processing events for this document.</span>
      </div>
    ) : (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {docLogs.map((ev, i) => (
          <div
            key={i}
            className="panel"
            style={{
              padding: '10px 14px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <StatusBadge status={ev.level} label={ev.stage} />
              <span style={{ fontSize: '12.5px', color: 'var(--text-primary)' }}>{ev.message}</span>
            </div>
            <span
              className="font-mono"
              style={{ fontSize: '11px', color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}
            >
              {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : '—'}
            </span>
          </div>
        ))}
      </div>
    )}
  </div>
);
