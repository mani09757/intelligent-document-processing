import React, { useEffect, useState } from 'react';
import { getHealth, getDbHealth } from '../api/health';
import { listDocuments } from '../api/documents';
import { getSystemStats, type SystemStatsResponse } from '../api/system';
import { useAuth } from '../context/AuthContext';
import type { SystemHealth, DatabaseHealth, DocumentRead } from '../api/types';
import { StatusBadge } from '../components/common/StatusBadge';
import { Server, Database, FileText, Cpu, ArrowRight, LogIn, Layers, Upload, AlertCircle } from 'lucide-react';

interface OverviewViewProps {
  onGoToDocuments: () => void;
  onGoToUpload: () => void;
}

export const OverviewView: React.FC<OverviewViewProps> = ({ onGoToDocuments, onGoToUpload }) => {
  const { isAuthenticated, openAuthModal } = useAuth();
  const [sysHealth, setSysHealth] = useState<SystemHealth | null>(null);
  const [dbHealth, setDbHealth] = useState<DatabaseHealth | null>(null);
  const [stats, setStats] = useState<SystemStatsResponse | null>(null);
  const [docs, setDocs] = useState<DocumentRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    const tasks: Promise<unknown>[] = [getHealth(), getDbHealth()];
    if (isAuthenticated) {
      tasks.push(listDocuments(), getSystemStats());
    }

    Promise.allSettled(tasks)
      .then((results) => {
        if (!isMounted) return;
        const [sysRes, dbRes, docsRes, statsRes] = results;
        if (sysRes?.status === 'fulfilled') setSysHealth(sysRes.value as SystemHealth);
        if (dbRes?.status === 'fulfilled') setDbHealth(dbRes.value as DatabaseHealth);
        if (docsRes?.status === 'fulfilled') {
          setDocs(docsRes.value as DocumentRead[]);
          setErrorMsg(null);
        } else if (!isAuthenticated) {
          setDocs([]);
        } else if (docsRes?.status === 'rejected') {
          setErrorMsg(docsRes.reason instanceof Error ? docsRes.reason.message : 'Failed to load workspace overview.');
        }
        if (statsRes?.status === 'fulfilled') setStats(statsRes.value as SystemStatsResponse);
        else if (!isAuthenticated) setStats(null);
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [isAuthenticated]);

  const completed = stats?.documents.by_status.completed ?? docs.filter((d) => d.status === 'completed').length;
  const processing = (stats?.documents.by_status.processing ?? 0) + (stats?.documents.by_status.pending ?? 0);
  const failed = stats?.documents.by_status.failed ?? docs.filter((d) => d.status === 'failed').length;

  return (
    <div className="page-container" style={{ maxWidth: '1120px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '20px', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <h1 className="page-title">IntelliDoc AI Overview</h1>
          <p className="page-subtitle" style={{ marginBottom: 0 }}>
            Intelligent Document Processing &amp; Retrieval-Augmented Generation Workspace
          </p>
        </div>

        <div style={{ display: 'flex', gap: '8px' }}>
          {isAuthenticated ? (
            <>
              <button type="button" className="btn btn-secondary" onClick={onGoToUpload}>
                <Upload size={14} />
                <span>Upload PDF</span>
              </button>
              <button type="button" className="btn btn-primary" onClick={onGoToDocuments}>
                <span>Open Documents</span>
                <ArrowRight size={14} />
              </button>
            </>
          ) : (
            <button type="button" className="btn btn-primary" onClick={openAuthModal}>
              <LogIn size={14} />
              <span>Sign In to Workspace</span>
            </button>
          )}
        </div>
      </div>

      {errorMsg && (
        <div className="callout callout-error" style={{ marginBottom: '16px' }}>
          <AlertCircle size={15} style={{ flexShrink: 0, marginTop: '2px' }} />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="kpi-grid">
        <div className="panel" style={{ padding: '16px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
            <span className="kpi-label">Backend API</span>
            <Server size={16} color="var(--color-primary)" />
          </div>
          <div className="kpi-value">{sysHealth?.status === 'healthy' ? 'Online' : loading ? 'Checking...' : 'Offline'}</div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            {sysHealth ? `v${sysHealth.version} • ${sysHealth.environment}` : 'FastAPI service'}
          </div>
        </div>

        <div className="panel" style={{ padding: '16px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
            <span className="kpi-label">PostgreSQL Store</span>
            <Database size={16} color="var(--color-emerald)" />
          </div>
          <div className="kpi-value">{dbHealth?.status === 'healthy' ? 'Connected' : loading ? 'Checking...' : 'Unavailable'}</div>
          <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            Authoritative chunk text store
          </div>
        </div>

        <div className="panel" style={{ padding: '16px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
            <span className="kpi-label">User Documents</span>
            <FileText size={16} color="var(--color-primary)" />
          </div>
          {isAuthenticated ? (
            <>
              <div className="kpi-value">{stats?.documents.total ?? docs.length}</div>
              <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
                {completed} completed • {processing} processing • {failed} failed
              </div>
            </>
          ) : (
            <div style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>Sign in to view document counts</div>
          )}
        </div>

        <div className="panel" style={{ padding: '16px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px' }}>
            <span className="kpi-label">Chunks &amp; Vectors</span>
            <Layers size={16} color="var(--color-violet)" />
          </div>
          {isAuthenticated && stats ? (
            <>
              <div className="kpi-value">{stats.chunks.total.toLocaleString()}</div>
              <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', marginTop: '4px' }}>
                {stats.vectors.user_vectors.toLocaleString()} user vectors • {stats.storage.total_mb} MB
              </div>
            </>
          ) : (
            <div style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>FAISS IndexFlatIP (dim=384)</div>
          )}
        </div>
      </div>

      <div className="panel" style={{ marginBottom: '20px' }}>
        <div className="panel-header">
          <span style={{ fontWeight: 600, fontSize: '14px' }}>Recent Documents</span>
          <Cpu size={15} color="var(--text-secondary)" />
        </div>
        {!isAuthenticated ? (
          <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            Sign in to view your uploaded PDFs and indexing status.
          </div>
        ) : docs.length === 0 ? (
          <div style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
            No documents uploaded yet. Upload a PDF to begin.
          </div>
        ) : (
          <div className="data-table-container" style={{ border: 'none', borderRadius: 0 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Status</th>
                  <th>Chunks</th>
                  <th>Size</th>
                  <th>Uploaded</th>
                </tr>
              </thead>
              <tbody>
                {docs.slice(0, 8).map((doc) => (
                  <tr key={doc.id} onClick={onGoToDocuments}>
                    <td style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{doc.filename}</td>
                    <td>
                      <StatusBadge status={doc.status} hasWarning={Boolean(doc.error_message)} />
                    </td>
                    <td className="font-mono">{doc.chunk_count}</td>
                    <td className="font-mono">{(doc.file_size / 1024).toFixed(1)} KB</td>
                    <td className="font-mono">{new Date(doc.upload_time).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
