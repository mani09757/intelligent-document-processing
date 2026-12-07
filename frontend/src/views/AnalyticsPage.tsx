import React from 'react';
import { BarChart3, Info } from 'lucide-react';

export interface QueryTelemetryEntry {
  timestamp: string;
  question: string;
  modelUsed: string;
  totalMs: number;
  embedMs: number;
  retrievalMs: number;
  contextMs: number;
  inferenceMs: number;
}

interface AnalyticsPageProps {
  telemetry: QueryTelemetryEntry[];
}

export const AnalyticsPage: React.FC<AnalyticsPageProps> = ({ telemetry }) => {
  const avg = (vals: number[]) => (vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0);

  return (
    <div style={{ height: '100%', overflowY: 'auto', padding: '24px 28px', maxWidth: '1080px', margin: '0 auto' }}>
      <h1 style={{ fontSize: '20px', fontWeight: 700, marginBottom: '4px' }}>Analytics &amp; Telemetry</h1>
      <p style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '20px' }}>
        Measured query retrieval, context construction, and local LLM generation durations from this session.
      </p>

      {telemetry.length === 0 ? (
        <div className="panel" style={{ padding: '32px', textAlign: 'center' }}>
          <BarChart3 size={32} color="var(--color-primary)" style={{ marginBottom: '10px', opacity: 0.6 }} />
          <div style={{ fontWeight: 600, fontSize: '14px', marginBottom: '4px' }}>No Query Telemetry Recorded Yet</div>
          <div style={{ fontSize: '12.5px', color: 'var(--text-secondary)', maxWidth: '420px', margin: '0 auto' }}>
            Run questions in Documents or AI Assistant to capture real embedding, FAISS retrieval,
            context construction, and LLM inference timings.
          </div>
        </div>
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px', marginBottom: '20px' }}>
            <div className="panel" style={{ padding: '14px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                Avg Embedding
              </div>
              <div className="font-mono" style={{ fontSize: '18px', fontWeight: 700, marginTop: '4px' }}>
                {avg(telemetry.map((t) => t.embedMs)).toFixed(0)} ms
              </div>
            </div>
            <div className="panel" style={{ padding: '14px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                Avg Retrieval
              </div>
              <div className="font-mono" style={{ fontSize: '18px', fontWeight: 700, marginTop: '4px' }}>
                {avg(telemetry.map((t) => t.retrievalMs)).toFixed(0)} ms
              </div>
            </div>
            <div className="panel" style={{ padding: '14px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                Avg LLM Inference
              </div>
              <div className="font-mono" style={{ fontSize: '18px', fontWeight: 700, marginTop: '4px' }}>
                {avg(telemetry.map((t) => t.inferenceMs)).toFixed(0)} ms
              </div>
            </div>
            <div className="panel" style={{ padding: '14px' }}>
              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                Avg Total Latency
              </div>
              <div className="font-mono" style={{ fontSize: '18px', fontWeight: 700, color: 'var(--color-primary)', marginTop: '4px' }}>
                {avg(telemetry.map((t) => t.totalMs)).toFixed(0)} ms
              </div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <span style={{ fontWeight: 600, fontSize: '14px' }}>Measured Query Log ({telemetry.length})</span>
              <span style={{ fontSize: '11px', color: 'var(--text-secondary)', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                <Info size={12} /> Session measurements only
              </span>
            </div>
            <div className="data-table-container" style={{ border: 'none', borderRadius: 0 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Question</th>
                    <th>Embed</th>
                    <th>Retrieval</th>
                    <th>Context</th>
                    <th>LLM</th>
                    <th>Total</th>
                  </tr>
                </thead>
                <tbody>
                  {telemetry.map((row, idx) => (
                    <tr key={idx}>
                      <td className="font-mono">{row.timestamp}</td>
                      <td style={{ maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {row.question}
                      </td>
                      <td className="font-mono">{row.embedMs.toFixed(0)}ms</td>
                      <td className="font-mono">{row.retrievalMs.toFixed(0)}ms</td>
                      <td className="font-mono">{row.contextMs.toFixed(0)}ms</td>
                      <td className="font-mono">{row.inferenceMs.toFixed(0)}ms</td>
                      <td className="font-mono" style={{ fontWeight: 600 }}>{row.totalMs.toFixed(0)}ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
