import React from 'react';
import { cn } from '../utils/cn';

interface LogoProps {
  variant?: 'light' | 'dark';
  compact?: boolean;
  className?: string;
}

/**
 * Geometric bridge/arch mark representing "Jana" (People) + "Setu" (Bridge).
 * Original civic-tech emblem — intentionally NOT patterned after any official government seal.
 */
export const Logo: React.FC<LogoProps> = ({ variant = 'dark', compact = false, className }) => {
  const textPrimary = variant === 'light' ? 'text-white' : 'text-navy-900';
  const textSecondary = variant === 'light' ? 'text-saffron-300' : 'text-saffron-600';

  return (
    <div className={cn('inline-flex items-center gap-2.5 select-none', className)}>
      <svg
        width="36"
        height="36"
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect
          width="40"
          height="40"
          rx="10"
          fill={variant === 'light' ? '#1b2e44' : '#0b1726'}
        />
        {/* Bridge pillars and connecting arch */}
        <path
          d="M7 27H33"
          stroke="#e89122"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <path
          d="M10 27C10 19.5 14.5 14 20 14C25.5 14 30 19.5 30 27"
          stroke="#ffffff"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <circle cx="20" cy="14" r="2.2" fill="#e89122" />
        <path d="M15 27V21" stroke="#9fb3c8" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M25 27V21" stroke="#9fb3c8" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M20 27V17.5" stroke="#14b8a6" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
      <div className="flex flex-col leading-none">
        <span className={cn('text-base font-bold tracking-tight', textPrimary)}>
          JANASETU{' '}
          {!compact && (
            <span className={cn('font-semibold text-sm ml-0.5', textSecondary)}>जनसेतु</span>
          )}
        </span>
        {!compact && (
          <span
            className={cn(
              'text-[10px] font-medium tracking-wider uppercase mt-0.5',
              variant === 'light' ? 'text-navy-200' : 'text-navy-500'
            )}
          >
            Civic Bridge Prototype
          </span>
        )}
      </div>
    </div>
  );
};
