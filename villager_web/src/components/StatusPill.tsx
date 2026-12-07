import React from 'react';
import { useLanguage } from '../context/LanguageContext';

const STYLE_MAP: Record<string, string> = {
  Pending: 'bg-warning-container text-warning',
  'In Progress': 'bg-info-container text-info',
  'Under Review': 'bg-info-container text-info',
  Resolved: 'bg-success-container text-success',
  Completed: 'bg-success-container text-success',
  Approved: 'bg-success-container text-success',
  Delayed: 'bg-error-container text-error',
  Rejected: 'bg-error-container text-error',
  Urgent: 'bg-error-container text-error',
  Tendering: 'bg-info-container text-info',
};

const KEY_MAP: Record<string, string> = {
  Pending: 'pending',
  'In Progress': 'inProgress',
  'Under Review': 'inProgress',
  Resolved: 'resolved',
  Completed: 'completed',
  Approved: 'resolved',
  Delayed: 'delayed',
  Rejected: 'rejected',
  Urgent: 'urgentBadge',
  Tendering: 'tendering',
};

export const StatusPill: React.FC<{ status: string }> = ({ status }) => {
  const { t } = useLanguage();
  const cls = STYLE_MAP[status] || 'bg-surface text-on-surface-variant';
  const label = KEY_MAP[status] ? t(KEY_MAP[status]) : status;

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold shrink-0 ${cls}`}>
      {label}
    </span>
  );
};
