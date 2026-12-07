import React from 'react';

function getStatusBadgeClass(status: string, hasWarning?: boolean): string {
  if (status === 'completed' || status === 'info') {
    return hasWarning ? 'badge-processing' : 'badge-ready';
  }
  if (status === 'failed' || status === 'error') {
    return 'badge-failed';
  }
  return 'badge-processing';
}

interface StatusBadgeProps {
  status: string;
  label?: string;
  hasWarning?: boolean;
  icon?: React.ReactNode;
  style?: React.CSSProperties;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  label,
  hasWarning,
  icon,
  style,
}) => (
  <span className={`badge ${getStatusBadgeClass(status, hasWarning)}`} style={style}>
    {icon}
    <span>{label ?? status}</span>
  </span>
);
