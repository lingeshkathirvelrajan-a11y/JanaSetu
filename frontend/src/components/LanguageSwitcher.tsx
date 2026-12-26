import React from 'react';
import { Globe } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';
import type { LanguageCode } from '../i18n/types';
import { cn } from '../utils/cn';

const LANGUAGE_OPTIONS: ReadonlyArray<{ code: LanguageCode; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'ta', label: 'தமிழ்' },
];

interface LanguageSwitcherProps {
  compact?: boolean;
}

export const LanguageSwitcher: React.FC<LanguageSwitcherProps> = ({ compact = false }) => {
  const { language, savingLanguage, setLanguage, t } = useLanguage();

  return (
    <div
      role="group"
      aria-label={t('nav.languageSwitcherLabel')}
      className={cn(
        'inline-flex items-center rounded-lg border border-navy-200 bg-white p-0.5 shrink-0',
        savingLanguage && 'opacity-80'
      )}
    >
      {!compact && (
        <Globe className="w-3.5 h-3.5 text-navy-500 ml-1.5 mr-1 shrink-0" aria-hidden="true" />
      )}
      {LANGUAGE_OPTIONS.map((opt) => {
        const selected = language === opt.code;
        return (
          <button
            key={opt.code}
            type="button"
            lang={opt.code}
            aria-pressed={selected}
            disabled={savingLanguage}
            onClick={() => void setLanguage(opt.code)}
            className={cn(
              'px-2 py-1 rounded-md text-xs font-medium transition-colors whitespace-nowrap',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-600 focus-visible:ring-offset-1',
              selected
                ? 'bg-navy-800 text-white'
                : 'text-navy-700 hover:bg-navy-50 hover:text-navy-900'
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
};
