import React from 'react';
import { cn } from '../utils/cn';

type BadgeTone = 'navy' | 'teal' | 'saffron' | 'slate' | 'red' | 'blue';

interface BadgeProps {
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  navy: 'bg-navy-50 text-navy-800 border-navy-200',
  teal: 'bg-civicteal-50 text-civicteal-700 border-civicteal-100',
  saffron: 'bg-saffron-50 text-saffron-700 border-saffron-200',
  slate: 'bg-slate-100 text-slate-700 border-slate-200',
  red: 'bg-red-50 text-red-800 border-red-200',
  blue: 'bg-blue-50 text-blue-800 border-blue-200',
};

export const Badge: React.FC<BadgeProps> = ({ children, tone = 'slate', className }) => (
  <span
    className={cn(
      'inline-flex items-center gap-1 px-2.5 py-0.5 text-xs font-medium rounded-full border',
      toneClasses[tone],
      className
    )}
  >
    {children}
  </span>
);
