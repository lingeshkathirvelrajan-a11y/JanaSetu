import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useAuth } from '../features/auth/AuthContext';
import { en } from '../i18n/en';
import { ta } from '../i18n/ta';
import type { LanguageCode, PartialTranslationDictionary } from '../i18n/types';
import { updateUserProfile } from '../services/authService';

const STORAGE_KEY = 'janasetu_preferred_language';

function parseLanguageCode(value: unknown): LanguageCode | null {
  if (value === 'en' || value === 'ta') return value;
  return null;
}

function readVisitorLanguage(): LanguageCode {
  try {
    return parseLanguageCode(localStorage.getItem(STORAGE_KEY)) ?? 'en';
  } catch {
    return 'en';
  }
}

function writeVisitorLanguage(lang: LanguageCode): void {
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    // Ignore storage quota/privacy-mode errors safely.
  }
}

function resolveKey(dict: PartialTranslationDictionary, path: string): string | undefined {
  const segments = path.split('.');
  let current: unknown = dict;
  for (const segment of segments) {
    if (current && typeof current === 'object' && segment in current) {
      current = (current as Record<string, unknown>)[segment];
    } else {
      return undefined;
    }
  }
  return typeof current === 'string' && current.length > 0 ? current : undefined;
}

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (_match, key: string) =>
    Object.prototype.hasOwnProperty.call(vars, key) ? String(vars[key]) : `{${key}}`
  );
}

interface LanguageContextValue {
  language: LanguageCode;
  savingLanguage: boolean;
  languageError: string | null;
  clearLanguageError: () => void;
  setLanguage: (next: LanguageCode) => Promise<void>;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

/**
 * Source-of-truth rules:
 * - Visitors: `localStorage` (`janasetu_preferred_language`), defaulting to `'en'`.
 * - Authenticated users: backend `user.preferred_language` from `GET /api/v1/me` is
 *   authoritative on login/session restore/account switch. Updating language updates
 *   UI immediately and persists via `PATCH /api/v1/me` without touching visitor storage
 *   or sending user IDs / unrelated fields. On API error, state reverts cleanly.
 * - Sign-out: restores visitor preference from `localStorage`.
 */
export const LanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isAuthenticated, loading: authLoading, refreshProfile } = useAuth();
  const [language, setLanguageState] = useState<LanguageCode>(() => readVisitorLanguage());
  const [savingLanguage, setSavingLanguage] = useState(false);
  const [languageError, setLanguageError] = useState<string | null>(null);

  const activeUserId = isAuthenticated && user ? user.id : null;
  const userPreferredLang = parseLanguageCode(user?.preferred_language);
  const prevUserIdRef = useRef<string | null>(null);
  const saveSeqRef = useRef(0);

  // Keep <html lang="..."> synchronized with the active UI language.
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  // Synchronize source-of-truth on auth transitions without race conditions.
  useEffect(() => {
    if (authLoading) return;

    const prevUserId = prevUserIdRef.current;
    if (activeUserId && activeUserId !== prevUserId) {
      // Visitor -> authenticated OR account switch: trust backend profile strictly.
      setLanguageState(userPreferredLang ?? 'en');
      setLanguageError(null);
    } else if (!activeUserId && prevUserId !== null) {
      // Sign out: revert cleanly to visitor localStorage preference.
      setLanguageState(readVisitorLanguage());
      setLanguageError(null);
    }
    prevUserIdRef.current = activeUserId;
  }, [activeUserId, authLoading, userPreferredLang]);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>): string => {
      const localized = language === 'ta' ? resolveKey(ta, key) : undefined;
      const fallback = resolveKey(en, key);
      const value = localized ?? fallback ?? key;
      return interpolate(value, vars);
    },
    [language]
  );

  const clearLanguageError = useCallback(() => {
    setLanguageError(null);
  }, []);

  const setLanguage = useCallback(
    async (next: LanguageCode) => {
      const safeNext = parseLanguageCode(next);
      if (!safeNext || safeNext === language) return;

      const previous = language;
      setLanguageError(null);
      setLanguageState(safeNext);

      if (!activeUserId) {
        writeVisitorLanguage(safeNext);
        return;
      }

      const seq = ++saveSeqRef.current;
      setSavingLanguage(true);
      try {
        await updateUserProfile({ preferred_language: safeNext });
        if (seq === saveSeqRef.current) {
          await refreshProfile().catch(() => {
            // Profile refresh is best-effort; PATCH already succeeded.
          });
        }
      } catch {
        if (seq === saveSeqRef.current) {
          setLanguageState(previous);
          setLanguageError(
            resolveKey(previous === 'ta' ? ta : en, 'nav.languageSaveFailed') ??
              en.nav.languageSaveFailed
          );
        }
      } finally {
        if (seq === saveSeqRef.current) {
          setSavingLanguage(false);
        }
      }
    },
    [activeUserId, language, refreshProfile]
  );

  return (
    <LanguageContext.Provider
      value={{
        language,
        savingLanguage,
        languageError,
        clearLanguageError,
        setLanguage,
        t,
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
};

export function useLanguage(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    throw new Error('useLanguage must be used inside <LanguageProvider>.');
  }
  return ctx;
}
