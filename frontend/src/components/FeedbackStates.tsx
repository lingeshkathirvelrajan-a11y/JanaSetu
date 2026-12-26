import React from 'react';
import { Loader2, AlertCircle } from 'lucide-react';

export const LoadingState: React.FC<{ label?: string }> = ({ label = 'Loading data...' }) => (
  <div
    role="status"
    className="flex items-center justify-center gap-2.5 py-10 text-sm text-navy-600"
  >
    <Loader2 className="w-4 h-4 animate-spin text-saffron-500" aria-hidden="true" />
    <span>{label}</span>
  </div>
);

export const ErrorBanner: React.FC<{ message: string; title?: string }> = ({
  title = 'Something went wrong',
  message,
}) => (
  <div
    role="alert"
    className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900 flex items-start gap-2.5"
  >
    <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-700" aria-hidden="true" />
    <div>
      <p className="font-semibold">{title}</p>
      <p className="text-red-800 mt-0.5">{message}</p>
    </div>
  </div>
);
