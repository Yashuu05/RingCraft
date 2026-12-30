import { useEffect } from 'react';
import type { ReactNode } from 'react';
import { useAuth } from '../../context/AuthContext';
import { SkeletonCard } from '../../design-system';

interface ProtectedRouteProps {
  onNavigate: (to: string, replace?: boolean) => void;
  children: ReactNode;
}

export default function ProtectedRoute({ onNavigate, children }: ProtectedRouteProps) {
  const { status } = useAuth();

  useEffect(() => {
    if (status === 'unauthenticated' || status === 'session_expired' || status === 'unconfigured') {
      onNavigate('/login', true);
    }
  }, [status, onNavigate]);

  if (status === 'initializing') {
    return (
      <div className="container" style={{ paddingBlock: '5rem', maxWidth: '36rem' }}>
        <SkeletonCard />
      </div>
    );
  }

  if (status !== 'authenticated') {
    return null;
  }

  return <>{children}</>;
}
