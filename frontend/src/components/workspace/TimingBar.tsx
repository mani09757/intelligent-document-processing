import React from 'react';
import type { QueryTimingBreakdown } from '../../api/types';

interface TimingBarProps {
  timing: QueryTimingBreakdown;
  totalSeconds: number;
}

export const TimingBar: React.FC<TimingBarProps> = ({ timing, totalSeconds }) => {
  const embedMs = (timing.embedding_time_seconds ?? timing.embedding ?? 0) * 1000;
  const retrievalMs = (timing.retrieval_time_seconds ?? timing.retrieval ?? 0) * 1000;
  const contextMs = (timing.context_construction_time_seconds ?? timing.context ?? 0) * 1000;
  const inferenceMs = (timing.inference_time_seconds ?? timing.inference ?? 0) * 1000;
  const totalMs = (timing.total_time_seconds ?? totalSeconds) * 1000;

  const sumKnown = embedMs + retrievalMs + contextMs + inferenceMs;
  const denom = sumKnown > 0 ? sumKnown : totalMs > 0 ? totalMs : 1;

  const pct = (ms: number) => (ms > 0 ? Math.max((ms / denom) * 100, 2) : 0);

  return (
    <div
      style={{
        backgroundColor: 'var(--bg-canvas)',
        border: '1px solid var(--border-subtle)',
        borderRadius: '10px',
        padding: '8px 10px',
        fontSize: '11px',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
        <span className="kpi-label" style={{ fontSize: '10px' }}>Latency Breakdown</span>
        <span className="font-mono tabular-nums" style={{ color: 'var(--text-primary)', fontWeight: 600 }}>
          {totalMs.toFixed(0)} ms total
        </span>
      </div>

      <div
        style={{
          display: 'flex',
          height: '6px',
          borderRadius: '999px',
          overflow: 'hidden',
          backgroundColor: 'var(--bg-subtle)',
          marginBottom: '8px',
        }}
      >
        <div title={`Embedding: ${embedMs.toFixed(1)} ms`} style={{ width: `${pct(embedMs)}%`, backgroundColor: 'var(--color-primary)' }} />
        <div title={`Retrieval: ${retrievalMs.toFixed(1)} ms`} style={{ width: `${pct(retrievalMs)}%`, backgroundColor: 'var(--color-violet)' }} />
        <div title={`Context Prep: ${contextMs.toFixed(1)} ms`} style={{ width: `${pct(contextMs)}%`, backgroundColor: 'var(--color-amber)' }} />
        <div title={`LLM Inference: ${inferenceMs.toFixed(1)} ms`} style={{ width: `${pct(inferenceMs)}%`, backgroundColor: 'var(--color-emerald)' }} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '4px', fontSize: '10.5px' }}>
        <div>
          <span style={{ color: 'var(--color-primary)', fontWeight: 500 }}>EMBED: </span>
          <span className="font-mono tabular-nums" style={{ color: 'var(--text-secondary)' }}>{embedMs.toFixed(0)}ms</span>
        </div>
        <div>
          <span style={{ color: 'var(--color-violet)', fontWeight: 500 }}>RETR: </span>
          <span className="font-mono tabular-nums" style={{ color: 'var(--text-secondary)' }}>{retrievalMs.toFixed(0)}ms</span>
        </div>
        <div>
          <span style={{ color: 'var(--color-amber)', fontWeight: 500 }}>CTX: </span>
          <span className="font-mono tabular-nums" style={{ color: 'var(--text-secondary)' }}>{contextMs.toFixed(0)}ms</span>
        </div>
        <div>
          <span style={{ color: 'var(--color-emerald)', fontWeight: 500 }}>INFER: </span>
          <span className="font-mono tabular-nums" style={{ color: 'var(--text-secondary)' }}>{inferenceMs.toFixed(0)}ms</span>
        </div>
      </div>
    </div>
  );
};
