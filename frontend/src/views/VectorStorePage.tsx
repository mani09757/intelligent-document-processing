import React, { useEffect, useState } from 'react';
import { getUserVectors, type UserVectorsResponse } from '../api/system';
import { useAuth } from '../context/AuthContext';
import { Database, AlertCircle } from 'lucide-react';

export const VectorStorePage: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const [data, setData] = useState<UserVectorsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      setErrorMsg(null);
      try {
        const res = await getUserVectors();
        if (active) setData(res);
      } catch (err) {
        if (active) setErrorMsg(err instanceof Error ? err.message : 'Failed to load vector store metrics.');
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  return (
    <div className="page-container">
      <h1 className="page-title">Vector Store</h1>
      <p className="page-subtitle">Embeddings stored in the FAISS index for your documents (vector ids are kept on each chunk in PostgreSQL).</p>

      {errorMsg && (
        <div className="callout callout-error" style={{ marginBottom: '16px' }}>
          <AlertCircle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      {!isAuthenticated ? (
        <div className="panel" style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Sign in to inspect your authorized vector store index.
        </div>
      ) : loading ? (
        <div className="panel" style={{ padding: '24px', color: 'var(--text-secondary)' }}>
          Loading vector store metadata...
        </div>
      ) : data ? (
        <>
          <div className="kpi-grid">
            <div className="panel" style={{ padding: '14px' }}>
              <div className="kpi-label">Embedding Model</div>
              <div className="font-mono" style={{ fontSize: '13px', fontWeight: 600, marginTop: '6px' }}>
                {data.embedding_model}
              </div>
            </div>
            <div className="panel" style={{ padding: '14px' }}>
              <div className="kpi-label">Dimensions</div>
              <div className="font-mono kpi-value">{data.embedding_dimension}</div>
            </div>
            <div className="panel" style={{ padding: '14px' }}>
              <div className="kpi-label">Index Type</div>
              <div className="font-mono" style={{ fontSize: '14px', fontWeight: 600, marginTop: '6px' }}>
                {data.index_type}
              </div>
            </div>
            <div className="panel" style={{ padding: '14px' }}>
              <div className="kpi-label">Your Indexed Vectors</div>
              <div className="font-mono kpi-value" style={{ color: 'var(--color-primary)' }}>
                {data.user_vector_count.toLocaleString()}
              </div>
            </div>
          </div>

          <div className="panel" style={{ marginBottom: '20px' }}>
            <div className="panel-header">
              <span style={{ fontWeight: 600, fontSize: '14px', display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <Database size={15} color="var(--color-primary)" />
                Vectors per Document
              </span>
            </div>
            <div className="data-table-container" style={{ border: 'none', borderRadius: 0 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Filename</th>
                    <th>Document ID</th>
                    <th>Vector Count</th>
                  </tr>
                </thead>
                <tbody>
                  {data.documents.map((d) => (
                    <tr key={d.document_id}>
                      <td style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{d.filename}</td>
                      <td className="font-mono">{d.document_id}</td>
                      <td className="font-mono">{d.vector_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

        </>
      ) : null}
    </div>
  );
};
