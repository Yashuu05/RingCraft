import { lazy, Suspense } from 'react';
import Header from './components/Header';
import Hero from './components/Hero';
import Problem from './components/Problem';
import Solution from './components/Solution';
import Features from './components/Features';
import Journey from './components/Journey';
import CallToAction from './components/CallToAction';
import Footer from './components/Footer';
import { AuthProvider, useAuth } from './context/AuthContext';
import { SkeletonCard, ToastProvider } from './design-system';
import { usePathname } from './lib/router';

const ProtectedRoute = lazy(() => import('./components/auth/ProtectedRoute'));
const LoginPage = lazy(() => import('./pages/auth/LoginPage'));
const SignupPage = lazy(() => import('./pages/auth/SignupPage'));
const ForgotPasswordPage = lazy(() => import('./pages/auth/ForgotPasswordPage'));
const AuthActionPage = lazy(() => import('./pages/auth/AuthActionPage'));
const OnboardingPage = lazy(() => import('./pages/auth/OnboardingPage'));
const WorkspacePlaceholderPage = lazy(() => import('./pages/auth/WorkspacePlaceholderPage'));
const DashboardPage = lazy(() => import('./pages/dashboard/DashboardPage'));
const WorkflowsPage = lazy(() => import('./pages/workflows/WorkflowsPage'));
const AgentConsolePage = lazy(() => import('./pages/agents/AgentConsolePage'));

const SHELL_ROUTES: Record<string, { title: string; description: string }> = {
  '/packages': {
    title: 'Packages (.ringflow)',
    description: 'Export, import, and install portable .ringflow workflow bundles.',
  },
  '/gallery': {
    title: 'Cloud Gallery',
    description: 'Discover published workflows and import immutable versions to your library.',
  },
  '/settings': {
    title: 'Preferences',
    description: 'Configure report language, output naming conventions, and session settings.',
  },
};

function RouteFallback() {
  return (
    <div className="container" style={{ paddingBlock: '5rem', maxWidth: '48rem' }}>
      <SkeletonCard />
    </div>
  );
}

function AppRoutes() {
  const { pathname, navigate } = usePathname();
  const { status } = useAuth();

  if (pathname === '/login') {
    if (status === 'authenticated') {
      navigate('/workspace', true);
      return null;
    }
    return (
      <Suspense fallback={<RouteFallback />}>
        <LoginPage onNavigate={navigate} />
      </Suspense>
    );
  }

  if (pathname === '/signup') {
    if (status === 'authenticated') {
      navigate('/onboarding', true);
      return null;
    }
    return (
      <Suspense fallback={<RouteFallback />}>
        <SignupPage onNavigate={navigate} />
      </Suspense>
    );
  }

  if (pathname === '/forgot-password') {
    return (
      <Suspense fallback={<RouteFallback />}>
        <ForgotPasswordPage onNavigate={navigate} />
      </Suspense>
    );
  }

  if (pathname === '/auth/action') {
    return (
      <Suspense fallback={<RouteFallback />}>
        <AuthActionPage onNavigate={navigate} />
      </Suspense>
    );
  }

  if (pathname === '/onboarding') {
    return (
      <Suspense fallback={<RouteFallback />}>
        <ProtectedRoute onNavigate={navigate}>
          <OnboardingPage onNavigate={navigate} />
        </ProtectedRoute>
      </Suspense>
    );
  }

  if (pathname === '/workspace') {
    return (
      <Suspense fallback={<RouteFallback />}>
        <ProtectedRoute onNavigate={navigate}>
          <DashboardPage onNavigate={navigate} />
        </ProtectedRoute>
      </Suspense>
    );
  }

  if (pathname === '/workflows') {
    return (
      <Suspense fallback={<RouteFallback />}>
        <ProtectedRoute onNavigate={navigate}>
          <WorkflowsPage onNavigate={navigate} />
        </ProtectedRoute>
      </Suspense>
    );
  }

  if (pathname === '/agents') {
    return (
      <Suspense fallback={<RouteFallback />}>
        <ProtectedRoute onNavigate={navigate}>
          <AgentConsolePage onNavigate={navigate} />
        </ProtectedRoute>
      </Suspense>
    );
  }

  const shellMeta = SHELL_ROUTES[pathname];
  if (shellMeta) {
    return (
      <Suspense fallback={<RouteFallback />}>
        <ProtectedRoute onNavigate={navigate}>
          <WorkspacePlaceholderPage
            currentPath={pathname}
            sectionTitle={shellMeta.title}
            sectionDescription={shellMeta.description}
            onNavigate={navigate}
          />
        </ProtectedRoute>
      </Suspense>
    );
  }

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Header onNavigate={navigate} />
      <main id="main">
        <Hero />
        <Problem />
        <Solution />
        <Features />
        <Journey />
        <CallToAction />
      </main>
      <Footer />
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <AppRoutes />
      </ToastProvider>
    </AuthProvider>
  );
}
