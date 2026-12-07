import React, { useEffect, useState, useCallback } from 'react';
import { getUserLogs, type SystemLogEvent } from '../api/system';
import { useAuth } from '../context/AuthContext';
import { StatusBadge } from '../components/common/StatusBadge';
import { Terminal, RefreshCw, AlertCircle } from 'lucide-react';

export const SystemLogsPage: React.FC = () => {
  const { isAuthenticated } = useAuth();
  const [events, setEvents] = useState<SystemLogEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    if (!isAuthenticated) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await getUserLogs();
      setEvents(res.events);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load logs.');
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    getUserLogs()
      .then((res) => {
        if (active) {
          setEvents(res.events);
          setErrorMsg(null);
        }
      })
      .catch((err) => {
        if (active) setErrorMsg(err instanceof Error ? err.message : 'Failed to load logs.');
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  return (
    <div className="page-container">
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '18px' }}>
        <div>
          <h1 className="page-title">System Logs</h1>
          <p className="page-subtitle" style={{ marginBottom: 0 }}>
            Authorized, sanitized document ingestion and pipeline events for your account.
          </p>
        </div>
        {isAuthenticated && (
          <button type="button" className="btn btn-secondary" onClick={() => void loadLogs()} disabled={loading}>
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>Refresh</span>
          </button>
        )}
      </div>

      {errorMsg && (
        <div className="callout callout-error" style={{ marginBottom: '16px' }}>
          <AlertCircle size={15} />
          <span>{errorMsg}</span>
        </div>
      )}

      {!isAuthenticated ? (
        <div className="panel" style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Sign in to view your document processing events.
        </div>
      ) : events.length === 0 ? (
        <div className="panel" style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          No processing events recorded yet.
        </div>
      ) : (
        <div className="panel">
          <div className="panel-header">
            <span style={{ fontWeight: 600, fontSize: '14px', display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
              <Terminal size={15} color="var(--color-primary)" />
              Event Stream ({events.length})
            </span>
          </div>
          <div className="data-table-container" style={{ border: 'none', borderRadius: 0 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Document</th>
                  <th>Stage</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev, idx) => (
                  <tr key={idx}>
                    <td className="font-mono" style={{ whiteSpace: 'nowrap' }}>
                      {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : '—'}
                    </td>
                    <td style={{ fontWeight: 500, color: 'var(--text-primary)' }}>{ev.filename}</td>
                    <td>
                      <StatusBadge status={ev.level} label={ev.stage} />
                    </td>
                    <td>{ev.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
