import type { ReactNode } from 'react';
import { BlockOctagonIcon, PackageFileIcon } from '../components/Icons';
import { Badge } from './Badge';

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: ReactNode;
  action?: ReactNode;
}

export function EmptyState({ title, description, icon, action }: EmptyStateProps) {
  return (
    <div className="ds-feedback-state">
      <div className="ds-feedback-icon">{icon ?? <PackageFileIcon />}</div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action && <div className="ds-feedback-actions">{action}</div>}
    </div>
  );
}

export interface ErrorStateProps {
  title: string;
  message: string;
  errorCode?: string;
  action?: ReactNode;
}

export function ErrorState({ title, message, errorCode, action }: ErrorStateProps) {
  return (
    <div className="ds-feedback-state ds-feedback-state--error" role="alert">
      <div className="ds-feedback-icon">
        <BlockOctagonIcon />
      </div>
      {errorCode && (
        <div style={{ marginBottom: '0.6rem' }}>
          <Badge tone="stop">{errorCode}</Badge>
        </div>
      )}
      <h3>{title}</h3>
      <p>{message}</p>
      {action && <div className="ds-feedback-actions">{action}</div>}
    </div>
  );
}
