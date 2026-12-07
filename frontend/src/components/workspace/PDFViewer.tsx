import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import pdfjsWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { fetchDocumentPdfBytes } from '../../api/documents';
import {
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Minimize2,
  Loader2,
  AlertCircle,
  FileText,
} from 'lucide-react';

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfjsWorker;

interface PDFViewerProps {
  documentId: string;
  filename: string;
  currentPage: number;
  onPageChange: (page: number) => void;
  onNumPagesLoaded?: (numPages: number) => void;
}

export const PDFViewer: React.FC<PDFViewerProps> = ({
  documentId,
  filename,
  currentPage,
  onPageChange,
  onNumPagesLoaded,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const pdfDocRef = useRef<pdfjsLib.PDFDocumentProxy | null>(null);
  const renderTaskRef = useRef<pdfjsLib.RenderTask | null>(null);

  const [numPages, setNumPages] = useState<number>(0);
  const [scale, setScale] = useState<number>(1.0);
  const [editingPageInput, setEditingPageInput] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [rendering, setRendering] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  const pageInput = editingPageInput ?? String(currentPage);

  // Load PDF document once per documentId
  useEffect(() => {
    let cancelled = false;

    if (pdfDocRef.current) {
      pdfDocRef.current.cleanup().catch(() => {});
      pdfDocRef.current = null;
    }

    const loadPdf = async () => {
      setLoading(true);
      setError(null);
      setNumPages(0);
      try {
        const buffer = await fetchDocumentPdfBytes(documentId);
        if (cancelled) return;
        const loadingTask = pdfjsLib.getDocument({ data: new Uint8Array(buffer) });
        const pdf = await loadingTask.promise;
        if (cancelled) {
          pdf.cleanup().catch(() => {});
          return;
        }
        pdfDocRef.current = pdf;
        setNumPages(pdf.numPages);
        onNumPagesLoaded?.(pdf.numPages);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unable to load PDF.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void loadPdf();

    return () => {
      cancelled = true;
      if (renderTaskRef.current) {
        renderTaskRef.current.cancel();
        renderTaskRef.current = null;
      }
      if (pdfDocRef.current) {
        pdfDocRef.current.cleanup().catch(() => {});
        pdfDocRef.current = null;
      }
    };
  }, [documentId, onNumPagesLoaded]);

  // Lazy render only the active page
  const renderPage = useCallback(async () => {
    const pdf = pdfDocRef.current;
    const canvas = canvasRef.current;
    if (!pdf || !canvas || numPages === 0) return;

    const safePage = Math.max(1, Math.min(currentPage, numPages));
    if (renderTaskRef.current) {
      renderTaskRef.current.cancel();
      renderTaskRef.current = null;
    }

    setRendering(true);
    try {
      const page = await pdf.getPage(safePage);
      const viewport = page.getViewport({ scale });
      const context = canvas.getContext('2d');
      if (!context) return;

      const outputScale = window.devicePixelRatio || 1;
      canvas.width = Math.floor(viewport.width * outputScale);
      canvas.height = Math.floor(viewport.height * outputScale);
      canvas.style.width = `${Math.floor(viewport.width)}px`;
      canvas.style.height = `${Math.floor(viewport.height)}px`;

      const transform = outputScale !== 1 ? [outputScale, 0, 0, outputScale, 0, 0] : undefined;
      const task = page.render({
        canvasContext: context,
        viewport,
        transform,
        canvas,
      });
      renderTaskRef.current = task;
      await task.promise;
    } catch (err: unknown) {
      if (err && typeof err === 'object' && 'name' in err && (err as { name: string }).name === 'RenderingCancelledException') {
        return;
      }
    } finally {
      setRendering(false);
    }
  }, [currentPage, numPages, scale]);

  useEffect(() => {
    renderPage();
  }, [renderPage]);

  const handleFitWidth = async () => {
    const pdf = pdfDocRef.current;
    const container = containerRef.current;
    if (!pdf || !container || numPages === 0) return;
    const safePage = Math.max(1, Math.min(currentPage, numPages));
    const page = await pdf.getPage(safePage);
    const unscaled = page.getViewport({ scale: 1.0 });
    const availWidth = Math.max(240, container.clientWidth - 32);
    setScale(Number((availWidth / unscaled.width).toFixed(2)));
  };

  const handlePageSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const parsed = parseInt(pageInput, 10);
    setEditingPageInput(null);
    if (!Number.isNaN(parsed) && numPages > 0) {
      onPageChange(Math.max(1, Math.min(parsed, numPages)));
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        backgroundColor: 'var(--bg-subtle)',
        borderRight: '1px solid var(--border-subtle)',
        ...(isFullscreen
          ? {
              position: 'fixed',
              inset: 0,
              zIndex: 1200,
              backgroundColor: 'var(--bg-subtle)',
            }
          : {}),
      }}
    >
      {/* Toolbar */}
      <div
        style={{
          padding: '6px 10px',
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '8px',
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 6px' }}
            disabled={currentPage <= 1 || numPages === 0}
            onClick={() => onPageChange(Math.max(1, currentPage - 1))}
            title="Previous page"
          >
            <ChevronLeft size={14} />
          </button>

          <form onSubmit={handlePageSubmit} style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <input
              type="text"
              value={pageInput}
              onChange={(e) => setEditingPageInput(e.target.value)}
              onBlur={() => setEditingPageInput(null)}
              style={{ width: '44px', padding: '3px 6px', textAlign: 'center', fontSize: '12px' }}
              aria-label="Page number"
            />
            <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
              / {numPages || '—'}
            </span>
          </form>

          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 6px' }}
            disabled={currentPage >= numPages || numPages === 0}
            onClick={() => onPageChange(Math.min(numPages, currentPage + 1))}
            title="Next page"
          >
            <ChevronRight size={14} />
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 6px' }}
            onClick={() => setScale((s) => Math.max(0.5, Number((s - 0.15).toFixed(2))))}
            title="Zoom out"
          >
            <ZoomOut size={14} />
          </button>
          <span className="font-mono tabular-nums" style={{ fontSize: '11px', minWidth: '42px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            {Math.round(scale * 100)}%
          </span>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 6px' }}
            onClick={() => setScale((s) => Math.min(2.5, Number((s + 0.15).toFixed(2))))}
            title="Zoom in"
          >
            <ZoomIn size={14} />
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 8px', fontSize: '11px' }}
            onClick={handleFitWidth}
            title="Fit to width"
          >
            Fit
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '4px 6px' }}
            onClick={() => setIsFullscreen((f) => !f)}
            title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
          >
            {isFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
          </button>
        </div>
      </div>

      {/* Canvas Viewport */}
      <div
        ref={containerRef}
        style={{
          flex: 1,
          overflow: 'auto',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          padding: '16px',
          position: 'relative',
        }}
      >
        {loading && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--text-secondary)', marginTop: '48px' }}>
            <Loader2 size={16} className="animate-spin" />
            <span>Loading {filename}...</span>
          </div>
        )}

        {error && !loading && (
          <div className="callout callout-warn" style={{ marginTop: '32px', maxWidth: '360px' }}>
            <AlertCircle size={15} />
            <div>
              <div style={{ fontWeight: 600 }}>PDF Preview Unavailable</div>
              <div>{error}</div>
            </div>
          </div>
        )}

        {!loading && !error && numPages === 0 && (
          <div style={{ color: 'var(--text-secondary)', marginTop: '48px', textAlign: 'center' }}>
            <FileText size={24} style={{ opacity: 0.4, marginBottom: '6px' }} />
            <div>No pages found in document.</div>
          </div>
        )}

        <canvas
          ref={canvasRef}
          style={{
            display: loading || error ? 'none' : 'block',
            boxShadow: '0 2px 10px rgba(17, 24, 39, 0.08)',
            backgroundColor: '#FFFFFF',
            borderRadius: '4px',
            opacity: rendering ? 0.85 : 1,
          }}
        />
      </div>
    </div>
  );
};
