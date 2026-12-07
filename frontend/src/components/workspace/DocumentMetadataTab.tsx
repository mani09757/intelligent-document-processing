import React from 'react';
import type { DocumentRead } from '../../api/types';

interface DocumentMetadataTabProps {
  documentSummary: DocumentRead;
  pageCountDisplay: number | null;
  statusLabel: string;
  extractionEngine?: string;
  docVectorCount: number | null;
}

export const DocumentMetadataTab: React.FC<DocumentMetadataTabProps> = ({
  documentSummary,
  pageCountDisplay,
  statusLabel,
  extractionEngine,
  docVectorCount,
}) => {
  const rows: Array<{ label: string; value: React.ReactNode; mono?: boolean }> = [
    { label: 'Document ID', value: documentSummary.id, mono: true },
    { label: 'Filename', value: documentSummary.filename },
    {
      label: 'File Size',
      value: `${documentSummary.file_size.toLocaleString()} bytes (${(documentSummary.file_size / 1024).toFixed(1)} KB)`,
      mono: true,
    },
    { label: 'Page Count', value: pageCountDisplay ?? '—', mono: true },
    { label: 'Upload Date', value: new Date(documentSummary.upload_time).toLocaleString(), mono: true },
    { label: 'Processing Status', value: `${statusLabel} (${documentSummary.progress_stage || '—'})` },
    { label: 'Extraction Engine', value: extractionEngine || 'PyMuPDF (fitz)', mono: true },
    { label: 'Chunk Count', value: documentSummary.chunk_count, mono: true },
    { label: 'Document Vectors (FAISS)', value: docVectorCount ?? '—', mono: true },
    { label: 'Processing Warnings', value: documentSummary.error_message || 'None' },
  ];

  return (
    <div style={{ flex: 1, overflowY: 'auto', padding: '16px' }}>
      <div className="data-table-container">
        <table className="data-table">
          <tbody>
            {rows.map((row) => (
              <tr key={row.label}>
                <td style={{ width: '220px', fontWeight: 600, color: 'var(--text-primary)' }}>
                  {row.label}
                </td>
                <td className={row.mono ? 'font-mono' : undefined}>{row.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
