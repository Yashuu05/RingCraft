import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import {
  GoogleAuthProvider,
  applyActionCode,
  confirmPasswordReset,
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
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

export interface AuthActionResult {
  needsOnboarding: boolean;
}

const ONBOARDING_KEY_PREFIX = 'ringcraft-onboarded:';

function readOnboardingFlag(uid: string): boolean {
  try {
    return localStorage.getItem(`${ONBOARDING_KEY_PREFIX}${uid}`) === 'true';
  } catch {
    return false;
  }
}

function writeOnboardingFlag(uid: string, value: boolean): void {
  try {
    if (value) {
      localStorage.setItem(`${ONBOARDING_KEY_PREFIX}${uid}`, 'true');
    } else {
      localStorage.removeItem(`${ONBOARDING_KEY_PREFIX}${uid}`);
    }
  } catch {
    // Ignore storage access errors
  }
}

interface AuthContextValue {
  status: AuthStatus;
  firebaseUser: User | null;
  profile: CloudProfileRead | null;
  capabilities: CapabilitiesResponse | null;
  localApiToken: string;
  setLocalApiToken: (token: string) => void;
  selectedLocalProfileId: string;
  setSelectedLocalProfileId: (profileId: string) => void;
  isLocalOfflineMode: boolean;
  sessionMessage: string | null;
  onboardingComplete: boolean;
  markOnboardingComplete: () => void;
  login: (email: string, password: string) => Promise<AuthActionResult>;
  loginWithGoogle: () => Promise<AuthActionResult>;
  signup: (displayName: string, email: string, password: string) => Promise<AuthActionResult>;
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
  const [selectedLocalProfileId, setSelectedLocalProfileIdState] = useState<string>(() => {
    try {
      return sessionStorage.getItem('ringcraft:selected_profile_id') || '';
    } catch {
      return '';
    }
  });
  const setSelectedLocalProfileId = useCallback((nextId: string) => {
    setSelectedLocalProfileIdState(nextId);
    try {
      if (nextId) {
        sessionStorage.setItem('ringcraft:selected_profile_id', nextId);
      } else {
        sessionStorage.removeItem('ringcraft:selected_profile_id');
      }
    } catch {
      // Ignore storage access errors
    }
  }, []);
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);
  const [onboardingComplete, setOnboardingComplete] = useState(false);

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
    const onboarded = readOnboardingFlag(user.uid);
    setOnboardingComplete(onboarded);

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
        setOnboardingComplete(false);
        setStatus('session_expired');
        setSessionMessage('Your session expired or was revoked. Please sign in again.');
        return { needsOnboarding: false };
      }
      setProfile(null);
      setStatus('authenticated');
    }
    return { needsOnboarding: !onboarded };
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

  const login = async (email: string, password: string): Promise<AuthActionResult> => {
    const auth = requireAuth();
    try {
      const cred = await signInWithEmailAndPassword(auth, email.trim(), password);
      setFirebaseUser(cred.user);
      return await syncWithBackend(cred.user, true);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const loginWithGoogle = async (): Promise<AuthActionResult> => {
    const auth = requireAuth();
    try {
      const provider = new GoogleAuthProvider();
      provider.setCustomParameters({ prompt: 'select_account' });
      const cred = await signInWithPopup(auth, provider);
      setFirebaseUser(cred.user);
      return await syncWithBackend(cred.user, true);
    } catch (err) {
      throw new Error(mapFirebaseError(err));
    }
  };

  const signup = async (
    displayName: string,
    email: string,
    password: string,
  ): Promise<AuthActionResult> => {
    const auth = requireAuth();
    try {
      const cred = await createUserWithEmailAndPassword(auth, email.trim(), password);
      await updateProfile(cred.user, { displayName: displayName.trim() });
      await sendEmailVerification(cred.user);
      writeOnboardingFlag(cred.user.uid, false);
      setOnboardingComplete(false);
      setFirebaseUser(cred.user);
      await syncWithBackend(cred.user, true);
      return { needsOnboarding: true };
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
    const mergedPayload: CloudProfileUpdate = {
      ...payload,
      preferences: payload.preferences
        ? {
            preferred_language:
              payload.preferences.preferred_language ??
              profile?.preferences.preferred_language ??
              'en',
            theme:
              payload.preferences.theme ??
              profile?.preferences.theme ??
              'system',
            output_naming_preference:
              payload.preferences.output_naming_preference ??
              profile?.preferences.output_naming_preference ??
              'snake_case',
            workflow_category_preference:
              payload.preferences.workflow_category_preference ??
              profile?.preferences.workflow_category_preference ??
              'general',
          }
        : undefined,
    };
    const updated = await updateMyCloudPreferences(idToken, mergedPayload);
    setProfile(updated);
    return updated;
  };

  const markOnboardingComplete = useCallback(() => {
    if (firebaseUser) {
      writeOnboardingFlag(firebaseUser.uid, true);
    }
    setOnboardingComplete(true);
  }, [firebaseUser]);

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

  const isLocalOfflineMode =
    capabilities?.app_mode !== 'CLOUD' &&
    (status === 'unconfigured' || capabilities?.capabilities?.firebase_authentication === 'not_available');

  return (
    <AuthContext.Provider
      value={{
        status,
        firebaseUser,
        profile,
        capabilities,
        localApiToken,
        setLocalApiToken,
        selectedLocalProfileId,
        setSelectedLocalProfileId,
        isLocalOfflineMode,
        sessionMessage,
        onboardingComplete,
        markOnboardingComplete,
        login,
        loginWithGoogle,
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
