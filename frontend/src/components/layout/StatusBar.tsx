import React from 'react';
import type { SystemHealth, DatabaseHealth } from '../../api/types';
import { Activity, Database, Cpu, Layers } from 'lucide-react';

interface StatusBarProps {
  sysHealth: SystemHealth | null;
  dbHealth: DatabaseHealth | null;
  isOnline: boolean;
  lastQueryLatencyMs?: number | null;
  activeModel?: string | null;
}

export const StatusBar: React.FC<StatusBarProps> = ({
  sysHealth,
  dbHealth,
  isOnline,
  lastQueryLatencyMs,
  activeModel,
}) => (
  <footer
    style={{
      height: 'var(--status-bar-height)',
      backgroundColor: 'var(--bg-canvas)',
      borderTop: '1px solid var(--border-subtle)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '0 12px',
      fontSize: '11px',
      color: 'var(--text-muted)',
      userSelect: 'none',
      zIndex: 50,
    }}
  >
    <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
        <span className={`status-dot ${isOnline && sysHealth?.status === 'healthy' ? 'healthy' : 'error'}`} />
        <span style={{ fontWeight: 500, color: isOnline ? 'var(--text-secondary)' : 'var(--color-rose)' }}>
          API {isOnline ? 'HEALTHY' : 'UNREACHABLE'}
        </span>
        {sysHealth && (
          <span className="font-mono tabular-nums" style={{ color: 'var(--text-disabled)' }}>
            v{sysHealth.version} [{sysHealth.environment}]
          </span>
        )}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
        <Database size={12} color="var(--text-disabled)" />
        <span className={`status-dot ${dbHealth?.status === 'healthy' ? 'healthy' : 'warning'}`} />
        <span style={{ color: 'var(--text-secondary)' }}>
          DB {dbHealth?.status === 'healthy' ? 'CONNECTED' : 'CHECKING'}
        </span>
      </div>
    </div>

    <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }} title="Default RAG Model">
        <Cpu size={12} color="var(--text-disabled)" />
        <span>LLM:</span>
        <span className="font-mono" style={{ color: 'var(--text-primary)' }}>
          {activeModel || 'Qwen2.5-Coder-1.5B (GGUF)'}
        </span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }} title="Dense Vector Embedding Model">
        <Layers size={12} color="var(--text-disabled)" />
        <span>EMBED:</span>
        <span className="font-mono" style={{ color: 'var(--text-secondary)' }}>
          all-MiniLM-L6-v2 (dim=384)
        </span>
      </div>

      {typeof lastQueryLatencyMs === 'number' && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <Activity size={12} color="var(--color-emerald)" />
          <span>LAST QUERY:</span>
          <span
            className="font-mono tabular-nums"
            style={{
              color:
                lastQueryLatencyMs < 2000
                  ? 'var(--color-emerald)'
                  : lastQueryLatencyMs < 8000
                  ? 'var(--color-amber)'
                  : 'var(--color-rose)',
              fontWeight: 600,
            }}
          >
            {lastQueryLatencyMs.toFixed(0)} ms
          </span>
        </div>
      )}
    </div>
  </footer>
);
