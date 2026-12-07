import React, { useState, useCallback, useRef } from 'react';
import type { DocumentRead } from '../api/types';
import { DocumentList } from '../components/workspace/DocumentList';
import { DocumentInspector, type InspectorTab } from '../components/workspace/DocumentInspector';
import { RagQueryPanel } from '../components/workspace/RagQueryPanel';
import { UploadModal } from '../components/workspace/UploadModal';
import { PanelLeftOpen, PanelRightOpen } from 'lucide-react';

interface WorkspaceViewProps {
  onQueryComplete: (
    latencyMs: number,
    modelUsed: string,
    question?: string,
    totalMs?: number,
    timing?: Record<string, number | undefined>
  ) => void;
  initialDoc?: DocumentRead | null;
}

export const WorkspaceView: React.FC<WorkspaceViewProps> = ({ onQueryComplete, initialDoc }) => {
  const [selectedDoc, setSelectedDoc] = useState<DocumentRead | null>(initialDoc || null);
  const [allDocs, setAllDocs] = useState<DocumentRead[]>([]);
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>('extracted');

  // On narrow windows the three panels leave the PDF viewer only ~150px wide,
  // so the document list starts collapsed there (it can be reopened).
  const [isLeftCollapsed, setIsLeftCollapsed] = useState(() => window.innerWidth < 1100);
  const [isRightCollapsed, setIsRightCollapsed] = useState(false);
  const [rightWidth, setRightWidth] = useState(390);
  const draggingRef = useRef(false);

  const handleSelectDoc = (doc: DocumentRead) => {
    setSelectedDoc(doc);
    setCurrentPage(1);
  };

  const handleDocumentsLoaded = useCallback((docs: DocumentRead[]) => {
    setAllDocs(docs);
    setSelectedDoc((prev) => {
      if (!prev) return docs[0] || null;
      const updated = docs.find((d) => d.id === prev.id);
      if (!updated) return docs[0] || null;
      if (
        updated.status !== prev.status ||
        updated.chunk_count !== prev.chunk_count ||
        updated.progress_stage !== prev.progress_stage ||
        updated.error_message !== prev.error_message ||
        updated.summary !== prev.summary
      ) {
        return updated;
      }
      return prev;
    });
  }, []);

  const handleNavigateCitation = (documentId: string, pageNumber: number) => {
    const target = allDocs.find((d) => d.id === documentId);
    if (target && target.id !== selectedDoc?.id) {
      setSelectedDoc(target);
    }
    setCurrentPage(pageNumber);
    setInspectorTab('extracted');
  };

  const startResize = () => {
    draggingRef.current = true;
    const onMove = (e: MouseEvent) => {
      if (!draggingRef.current) return;
      const next = Math.max(300, Math.min(600, window.innerWidth - e.clientX));
      setRightWidth(next);
    };
    const onUp = () => {
      draggingRef.current = false;
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  return (
    <div
      style={{
        display: 'flex',
        height: '100%',
        width: '100%',
        position: 'relative',
        overflow: 'hidden',
        backgroundColor: 'var(--bg-canvas)',
      }}
    >
      {/* Left Panel: Document Library */}
      <div
        style={{
          width: isLeftCollapsed ? '0px' : '260px',
          minWidth: isLeftCollapsed ? '0px' : '260px',
          height: '100%',
          overflow: 'hidden',
          display: isLeftCollapsed ? 'none' : 'block',
        }}
      >
        <DocumentList
          selectedDocId={selectedDoc?.id || null}
          onSelectDocument={handleSelectDoc}
          onOpenUpload={() => setIsUploadOpen(true)}
          refreshTrigger={refreshTrigger}
          onCollapse={() => setIsLeftCollapsed(true)}
          onDocumentsLoaded={handleDocumentsLoaded}
        />
      </div>

      {isLeftCollapsed && (
        <button
          type="button"
          onClick={() => setIsLeftCollapsed(false)}
          className="btn btn-secondary"
          style={{
            position: 'absolute',
            left: '10px',
            top: '10px',
            zIndex: 30,
            padding: '5px 9px',
          }}
          title="Show Document Library"
        >
          <PanelLeftOpen size={14} />
        </button>
      )}

      {/* Center Panel: PDF Viewer & Extracted Content */}
      <div
        style={{
          flex: 1,
          height: '100%',
          minWidth: 0,
          position: 'relative',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <DocumentInspector
          documentSummary={selectedDoc}
          onRefreshList={() => setRefreshTrigger((prev) => prev + 1)}
          currentPage={currentPage}
          onPageChange={setCurrentPage}
          activeTab={inspectorTab}
          onTabChange={setInspectorTab}
        />
      </div>

      {!isRightCollapsed && (
        <div
          onMouseDown={startResize}
          title="Drag to resize AI Assistant"
          style={{
            width: '4px',
            cursor: 'col-resize',
            backgroundColor: 'transparent',
            transition: 'background-color 0.15s ease',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.backgroundColor = 'var(--border-medium)';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.backgroundColor = 'transparent';
          }}
        />
      )}

      {isRightCollapsed && (
        <button
          type="button"
          onClick={() => setIsRightCollapsed(false)}
          className="btn btn-secondary"
          style={{
            position: 'absolute',
            right: '10px',
            top: '10px',
            zIndex: 30,
            padding: '5px 9px',
          }}
          title="Show AI Assistant"
        >
          <PanelRightOpen size={14} />
        </button>
      )}

      {/* Right Panel: AI Assistant */}
      <div
        style={{
          width: isRightCollapsed ? '0px' : `${rightWidth}px`,
          minWidth: isRightCollapsed ? '0px' : `${rightWidth}px`,
          height: '100%',
          overflow: 'hidden',
          display: isRightCollapsed ? 'none' : 'block',
        }}
      >
        <RagQueryPanel
          selectedDoc={selectedDoc}
          onQueryComplete={onQueryComplete}
          onCollapse={() => setIsRightCollapsed(true)}
          onNavigateCitation={handleNavigateCitation}
        />
      </div>

      <UploadModal
        isOpen={isUploadOpen}
        onClose={() => setIsUploadOpen(false)}
        onUploadSuccess={() => setRefreshTrigger((prev) => prev + 1)}
      />
    </div>
  );
};
