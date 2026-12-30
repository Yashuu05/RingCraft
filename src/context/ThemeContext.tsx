import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';

export type ThemeMode = 'light' | 'dark';

interface ThemeContextValue {
  theme: ThemeMode;
  toggleTheme: (originEl?: HTMLElement | null) => void;
  setTheme: (next: ThemeMode) => void;
}

const STORAGE_KEY = 'ringcraft-theme';
const ThemeContext = createContext<ThemeContextValue | null>(null);

function getInitialTheme(): ThemeMode {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === 'light' || saved === 'dark') return saved;
  } catch {
    // Ignore storage access errors
  }
  if (typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark';
  }
  return 'light';
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeMode>(getInitialTheme);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = (e: MediaQueryListEvent) => {
      try {
        if (!localStorage.getItem(STORAGE_KEY)) {
          setThemeState(e.matches ? 'dark' : 'light');
        }
      } catch {
        setThemeState(e.matches ? 'dark' : 'light');
      }
    };
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  const setTheme = useCallback((next: ThemeMode) => {
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage access errors
    }
    setThemeState(next);
  }, []);

  const toggleTheme = useCallback(
    (originEl?: HTMLElement | null) => {
      const next: ThemeMode = theme === 'light' ? 'dark' : 'light';
      const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const doc = document as Document & {
        startViewTransition?: (cb: () => void) => { ready: Promise<void> };
      };

      if (reduceMotion || typeof doc.startViewTransition !== 'function') {
        setTheme(next);
        return;
      }

      const rect = originEl?.getBoundingClientRect();
      const x = rect ? rect.left + rect.width / 2 : window.innerWidth - 48;
      const y = rect ? rect.top + rect.height / 2 : 36;
      const maxRadius = Math.hypot(
        Math.max(x, window.innerWidth - x),
        Math.max(y, window.innerHeight - y),
      );

      document.documentElement.style.setProperty('--wipe-x', `${Math.round(x)}px`);
      document.documentElement.style.setProperty('--wipe-y', `${Math.round(y)}px`);
      document.documentElement.style.setProperty('--wipe-r', `${Math.ceil(maxRadius)}px`);

      doc.startViewTransition(() => {
        document.documentElement.setAttribute('data-theme', next);
        setTheme(next);
      });
    },
    [theme, setTheme],
  );

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used within a ThemeProvider.');
  return ctx;
}
