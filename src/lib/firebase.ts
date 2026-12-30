import { initializeApp, getApps } from 'firebase/app';
import type { FirebaseApp } from 'firebase/app';
import { getAuth } from 'firebase/auth';
import type { Auth } from 'firebase/auth';
import { getFirestore } from 'firebase/firestore';
import type { Firestore } from 'firebase/firestore';

const viteEnv = (import.meta as { env?: Record<string, string | undefined> }).env;

const firebaseConfig = {
  apiKey: viteEnv?.VITE_FIREBASE_API_KEY,
  authDomain: viteEnv?.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: viteEnv?.VITE_FIREBASE_PROJECT_ID,
  storageBucket: viteEnv?.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: viteEnv?.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId: viteEnv?.VITE_FIREBASE_APP_ID,
};

export const isFirebaseWebConfigured = Boolean(
  firebaseConfig.apiKey &&
    firebaseConfig.authDomain &&
    firebaseConfig.projectId &&
    firebaseConfig.appId,
);

let cachedApp: FirebaseApp | null = null;
let cachedAuth: Auth | null = null;
let cachedDb: Firestore | null = null;

export function getFirebaseApp(): FirebaseApp | null {
  if (!isFirebaseWebConfigured) return null;
  if (cachedApp) return cachedApp;

  cachedApp = getApps().length > 0 ? getApps()[0] : initializeApp(firebaseConfig);
  return cachedApp;
}

export function getFirebaseAuth(): Auth | null {
  const app = getFirebaseApp();
  if (!app) return null;
  if (cachedAuth) return cachedAuth;

  cachedAuth = getAuth(app);
  return cachedAuth;
}

export function getFirebaseFirestore(): Firestore | null {
  const app = getFirebaseApp();
  if (!app) return null;
  if (cachedDb) return cachedDb;

  cachedDb = getFirestore(app);
  return cachedDb;
}

export function mapFirebaseError(error: unknown): string {
  const code =
    typeof error === 'object' && error !== null && 'code' in error
      ? String((error as { code: unknown }).code)
      : '';

  switch (code) {
    case 'auth/invalid-email':
      return 'Enter a valid email address.';
    case 'auth/user-disabled':
      return 'This account has been disabled.';
    case 'auth/user-not-found':
    case 'auth/wrong-password':
    case 'auth/invalid-credential':
      return 'Incorrect email or password.';
    case 'auth/email-already-in-use':
      return 'An account with this email already exists.';
    case 'auth/weak-password':
      return 'Password must be at least 6 characters.';
    case 'auth/too-many-requests':
      return 'Too many attempts. Please wait a moment and try again.';
    case 'auth/expired-action-code':
      return 'This verification or reset link has expired. Request a new one.';
    case 'auth/invalid-action-code':
      return 'This verification or reset link is invalid or has already been used.';
    case 'auth/popup-closed-by-user':
    case 'auth/cancelled-popup-request':
      return 'Google sign-in was cancelled before completion.';
    case 'auth/popup-blocked':
      return 'Your browser blocked the Google sign-in popup. Allow popups for this site and try again.';
    case 'auth/account-exists-with-different-credential':
      return 'An account already exists with this email using a different sign-in method.';
    case 'auth/network-request-failed':
      return 'Network error while contacting authentication service.';
    default:
      return error instanceof Error ? error.message : 'Authentication failed.';
  }
}
