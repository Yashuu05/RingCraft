import Header from './components/Header';
import Hero from './components/Hero';
import Problem from './components/Problem';
import Solution from './components/Solution';
import Features from './components/Features';
import Journey from './components/Journey';
import CallToAction from './components/CallToAction';
import Footer from './components/Footer';
import ProtectedRoute from './components/auth/ProtectedRoute';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './design-system';
import { usePathname } from './lib/router';
import AuthActionPage from './pages/auth/AuthActionPage';
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage';
import LoginPage from './pages/auth/LoginPage';
import OnboardingPage from './pages/auth/OnboardingPage';
import SignupPage from './pages/auth/SignupPage';
import WorkspacePlaceholderPage from './pages/auth/WorkspacePlaceholderPage';

function AppRoutes() {
  const { pathname, navigate } = usePathname();
  const { status } = useAuth();

  if (pathname === '/login') {
    if (status === 'authenticated') {
      navigate('/workspace', true);
      return null;
    }
    return <LoginPage onNavigate={navigate} />;
  }

  if (pathname === '/signup') {
    if (status === 'authenticated') {
      navigate('/onboarding', true);
      return null;
    }
    return <SignupPage onNavigate={navigate} />;
  }

  if (pathname === '/forgot-password') {
    return <ForgotPasswordPage onNavigate={navigate} />;
  }

  if (pathname === '/auth/action') {
    return <AuthActionPage onNavigate={navigate} />;
  }

  if (pathname === '/onboarding') {
    return (
      <ProtectedRoute onNavigate={navigate}>
        <OnboardingPage onNavigate={navigate} />
      </ProtectedRoute>
    );
  }

  if (pathname === '/workspace') {
    return (
      <ProtectedRoute onNavigate={navigate}>
        <WorkspacePlaceholderPage onNavigate={navigate} />
      </ProtectedRoute>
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
