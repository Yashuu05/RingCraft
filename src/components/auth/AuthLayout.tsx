import type { ReactNode } from 'react';
import mark from '../../assets/ringcraft-mark.png';
import wordmark from '../../assets/ringcraft-wordmark.png';
import { Badge, Heading, Text } from '../../design-system';
import { useAuth } from '../../context/AuthContext';
import { ArrowRightIcon, ShieldCheckIcon } from '../Icons';

interface AuthLayoutProps {
  title: string;
  subtitle: string;
  onNavigate: (to: string) => void;
  children: ReactNode;
}

export default function AuthLayout({
  title,
  subtitle,
  onNavigate,
  children,
}: AuthLayoutProps) {
  const { status, capabilities } = useAuth();

  return (
    <div className="auth-shell">
      <aside className="auth-brand-pane" aria-label="RingCraft security overview">
        <a
          href="/"
          className="brand"
          onClick={(e) => {
            e.preventDefault();
            onNavigate('/');
          }}
        >
          <img className="logo-blend brand-mark" src={mark} alt="" width={40} height={40} />
          <img className="logo-blend brand-word" src={wordmark} alt="RingCraft" width={118} height={26} />
        </a>

        <div className="auth-brand-copy">
          <Badge tone="info" dot>
            {capabilities?.app_mode ? `${capabilities.app_mode} mode` : 'Hybrid Local + Cloud'}
          </Badge>
          <Heading as="h2" size="h2" className="auth-brand-title">
            Build it once. Share it forever.
          </Heading>
          <Text variant="lead">
            Your cloud profile syncs portable workflows and language preferences, while local
            execution stays guarded by deterministic policy checks and explicit approvals.
          </Text>

          <ul className="auth-guarantees">
            <li>
              <ShieldCheckIcon />
              <span>Firebase ID tokens never grant local filesystem permissions.</span>
            </li>
            <li>
              <ShieldCheckIcon />
              <span>Local runtime tokens stay in session memory only.</span>
            </li>
          </ul>
        </div>

        <a
          href="/"
          className="auth-back-link"
          onClick={(e) => {
            e.preventDefault();
            onNavigate('/');
          }}
        >
          <span>Back to landing page</span>
          <ArrowRightIcon />
        </a>
      </aside>

      <main className="auth-form-pane">
        <div className="auth-card-wrap">
          <header className="auth-card-head">
            <Heading as="h1" size="h3">
              {title}
            </Heading>
            <Text variant="muted">{subtitle}</Text>
          </header>

          {status === 'unconfigured' && (
            <div className="auth-notice auth-notice--warn" role="status">
              <strong>Firebase Web Config Missing:</strong> Add{' '}
              <code>VITE_FIREBASE_API_KEY</code>, <code>VITE_FIREBASE_AUTH_DOMAIN</code>,{' '}
              <code>VITE_FIREBASE_PROJECT_ID</code>, and <code>VITE_FIREBASE_APP_ID</code> to{' '}
              <code>.env.local</code> to enable live authentication.
            </div>
          )}

          {children}
        </div>
      </main>
    </div>
  );
}
