import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import {
  applyActionCode,
  confirmPasswordReset,
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signOut,
  updateProfile,
  verifyPasswordResetCode,
} from 'firebase/auth';
import type { User } from 'firebase/auth';
import {
  bootstrapCloudProfile,
  fetchCapabilities,
  updateMyCloudPreferences,
} from '../api/auth';
import { RingCraftRequestError } from '../api/client';
import {
  getFirebaseAuth,
  isFirebaseWebConfigured,
  mapFirebaseError,
} from '../lib/firebase';
import type {
  CapabilitiesResponse,
  CloudProfileRead,
  CloudProfileUpdate,
} from '../types/api';

export type AuthStatus =
  | 'initializing'
  | 'unauthenticated'
  | 'authenticated'
  | 'session_expired'
  | 'unconfigured';

interface AuthContextValue {
  status: AuthStatus;
  firebaseUser: User | null;
  profile: CloudProfileRead | null;
  capabilities: CapabilitiesResponse | null;
  localApiToken: string;
  setLocalApiToken: (token: string) => void;
  sessionMessage: string | null;
  onboardingComplete: boolean;
  markOnboardingComplete: () => void;
  login: (email: string, password: string) => Promise<void>;
  signup: (displayName: string, email: string, password: string) => Promise<void>;
  sendPasswordReset: (email: string) => Promise<void>;
  verifyResetCode: (oobCode: string) => Promise<string>;
  confirmReset: (oobCode: string, newPassword: string) => Promise<void>;
  verifyEmailCode: (oobCode: string) => Promise<void>;
  resendVerificationEmail: () => Promise<void>;
  refreshVerificationStatus: () => Promise<boolean>;
  savePreferences: (payload: CloudProfileUpdate) => Promise<CloudProfileRead>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>(
    isFirebaseWebConfigured ? 'initializing' : 'unconfigured',
  );
  const [firebaseUser, setFirebaseUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<CloudProfileRead | null>(null);
  const [capabilities, setCapabilities] = useState<CapabilitiesResponse | null>(null);
  const [localApiToken, setLocalApiToken] = useState('');
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);
  const [onboardingComplete, setOnboardingComplete] = useState(false);

  // Fetch backend capabilities on startup (non-blocking if backend is offline)
  useEffect(() => {
    let active = true;
    fetchCapabilities()
      .then((caps) => {
        if (active) setCapabilities(caps);
      })
      .catch(() => {
        if (active) setCapabilities(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const syncWithBackend = useCallback(async (user: User, forceRefresh = false) => {
    try {
      const idToken = await user.getIdToken(forceRefresh);
      const cloudProfile = await bootstrapCloudProfile(idToken);
      setProfile(cloudProfile);
      setStatus('authenticated');
      setSessionMessage(null);
    } catch (err) {
      if (err instanceof RingCraftRequestError && err.status === 401) {
        const auth = getFirebaseAuth();
        if (auth) await signOut(auth);
        setFirebaseUser(null);
        setProfile(null);
        setStatus('session_expired');
        setSessionMessage('Your session expired or was revoked. Please sign in again.');
        return;
      }
      // Backend cloud mode may be offline/disabled in LOCAL mode; keep Firebase user authenticated
      setProfile(null);
      setStatus('authenticated');
    }
  }, []);

  useEffect(() => {
    const auth = getFirebaseAuth();
    if (!auth) {
      setStatus('unconfigured');
      return;
    }

    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      setFirebaseUser(user);
      if (!user) {
        setProfile(null);
        setOnboardingComplete(false);
        setStatus((prev) => (prev === 'session_expired' ? 'session_expired' : 'unauthenticated'));
        return;
      }
      await syncWithBackend(user);
    });

    return () => unsubscribe();
  }, [syncWithBackend]);

  const requireAuth = () => {
    const auth = getFirebaseAuth();
    if (!auth) {
      throw new Error(
        'Firebase Web configuration (VITE_FIREBASE_*) is not set in .env.local.',
      );
    }
    return auth;
  };

  const login = async (email: string, password: string) => {
    const auth = requireAuth();
    try {
      const cred = await signInWithEmailAndPassword(auth, email.trim(), password);
      setFirebaseUser(cred.user);
      await syncWithBackend(cred.user, true);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const signup = async (displayName: string, email: string, password: string) => {
    const auth = requireAuth();
    try {
      const cred = await createUserWithEmailAndPassword(auth, email.trim(), password);
      await updateProfile(cred.user, { displayName: displayName.trim() });
      await sendEmailVerification(cred.user);
      setFirebaseUser(cred.user);
      setOnboardingComplete(false);
      await syncWithBackend(cred.user, true);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const sendPasswordReset = async (email: string) => {
    const auth = requireAuth();
    try {
      await sendPasswordResetEmail(auth, email.trim());
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const verifyResetCode = async (oobCode: string) => {
    const auth = requireAuth();
    try {
      return await verifyPasswordResetCode(auth, oobCode);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const confirmReset = async (oobCode: string, newPassword: string) => {
    const auth = requireAuth();
    try {
      await confirmPasswordReset(auth, oobCode, newPassword);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const verifyEmailCode = async (oobCode: string) => {
    const auth = requireAuth();
    try {
      await applyActionCode(auth, oobCode);
      if (auth.currentUser) {
        await auth.currentUser.reload();
        await syncWithBackend(auth.currentUser, true);
      }
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const resendVerificationEmail = async () => {
    const auth = requireAuth();
    if (!auth.currentUser) throw new Error('Sign in first to resend verification email.');
    try {
      await sendEmailVerification(auth.currentUser);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const refreshVerificationStatus = async () => {
    const auth = requireAuth();
    if (!auth.currentUser) return false;
    await auth.currentUser.reload();
    setFirebaseUser(auth.currentUser);
    if (auth.currentUser.emailVerified) {
      await syncWithBackend(auth.currentUser, true);
    }
    return auth.currentUser.emailVerified;
  };

  const savePreferences = async (payload: CloudProfileUpdate) => {
    if (!firebaseUser) {
      throw new Error('Authentication required.');
    }
    const idToken = await firebaseUser.getIdToken();
    const updated = await updateMyCloudPreferences(idToken, payload);
    setProfile(updated);
    return updated;
  };

  const logout = async () => {
    const auth = getFirebaseAuth();
    if (auth) await signOut(auth);
    setFirebaseUser(null);
    setProfile(null);
    setLocalApiToken('');
    setSessionMessage(null);
    setOnboardingComplete(false);
    setStatus(isFirebaseWebConfigured ? 'unauthenticated' : 'unconfigured');
  };

  return (
    <AuthContext.Provider
      value={{
        status,
        firebaseUser,
        profile,
        capabilities,
        localApiToken,
        setLocalApiToken,
        sessionMessage,
        onboardingComplete,
        markOnboardingComplete: () => setOnboardingComplete(true),
        login,
        signup,
        sendPasswordReset,
        verifyResetCode,
        confirmReset,
        verifyEmailCode,
        resendVerificationEmail,
        refreshVerificationStatus,
        savePreferences,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider.');
  return ctx;
}
