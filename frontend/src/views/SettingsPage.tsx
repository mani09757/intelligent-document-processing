import React, { useEffect, useState } from 'react';
import { getPipelineConfig, type PipelineConfigResponse } from '../api/system';
import { useAuth } from '../context/AuthContext';
import { User, Cpu, ShieldCheck, AlertCircle } from 'lucide-react';

export const SettingsPage: React.FC = () => {
  const { isAuthenticated, userEmail } = useAuth();
  const [config, setConfig] = useState<PipelineConfigResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    getPipelineConfig()
      .then((res) => {
        setConfig(res);
        setErrorMsg(null);
      })
      .catch((err) => setErrorMsg(err instanceof Error ? err.message : 'Failed to load pipeline configuration.'));
  }, [isAuthenticated]);

  return (
    <div className="page-container" style={{ maxWidth: '920px' }}>
      <h1 className="page-title">Settings &amp; Configuration</h1>
      <p className="page-subtitle">User profile and read-only backend model &amp; pipeline parameters.</p>

      {errorMsg && (
        <div className="callout callout-error" style={{ marginBottom: '16px' }}>
          <AlertCircle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="panel" style={{ padding: '16px', marginBottom: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
          <User size={16} color="var(--color-primary)" />
          <span style={{ fontWeight: 600, fontSize: '14px' }}>User Profile</span>
        </div>
        <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
          Account Email:{' '}
          <strong style={{ color: 'var(--text-primary)' }}>
            {isAuthenticated ? userEmail || 'Authenticated User' : 'Not signed in'}
          </strong>
        </div>
      </div>

      {isAuthenticated && config && (
        <div className="panel" style={{ padding: '16px', marginBottom: '16px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
            <Cpu size={16} color="var(--color-primary)" />
            <span style={{ fontWeight: 600, fontSize: '14px' }}>Read-Only Model &amp; Pipeline Configuration</span>
          </div>
          <div className="data-table-container">
            <table className="data-table">
              <tbody>
                <tr>
                  <td style={{ fontWeight: 600 }}>LLM Provider / Model</td>
                  <td className="font-mono">{config.llm.model} ({config.llm.threads} CPU threads)</td>
                </tr>
                <tr>
                  <td style={{ fontWeight: 600 }}>LLM Context / Max New Tokens</td>
                  <td className="font-mono">{config.llm.context_size} ctx / {config.llm.max_new_tokens} max tokens</td>
                </tr>
                <tr>
                  <td style={{ fontWeight: 600 }}>Embedding Model</td>
                  <td className="font-mono">{config.embedding.model} (dim={config.embedding.dimension})</td>
                </tr>
                <tr>
                  <td style={{ fontWeight: 600 }}>Chunking Strategy</td>
                  <td className="font-mono">size={config.chunking.chunk_size}, overlap={config.chunking.chunk_overlap}</td>
                </tr>
                <tr>
                  <td style={{ fontWeight: 600 }}>Retrieval</td>
                  <td className="font-mono">{config.retrieval.method} (top_k={config.retrieval.top_k}, threshold={config.retrieval.similarity_threshold}, context={config.retrieval.context_tokens} tokens)</td>
                </tr>
                <tr>
                  <td style={{ fontWeight: 600 }}>OCR Engine</td>
                  <td className="font-mono">
                    {config.extraction.engine} (OCR {config.extraction.ocr_enabled ? (config.extraction.ocr_available ? `enabled: ${config.extraction.ocr_language}, ${config.extraction.ocr_dpi} DPI` : 'enabled but Tesseract not found') : 'disabled'})
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="panel" style={{ padding: '16px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
          <ShieldCheck size={16} color="var(--color-emerald)" />
          <span style={{ fontWeight: 600, fontSize: '14px' }}>Application Info</span>
        </div>
        <div style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>
          IntelliDoc AI — Local-first Document Intelligence Workspace powered by hybrid retrieval and grounded citations.
        </div>
      </div>
    </div>
  );
};
