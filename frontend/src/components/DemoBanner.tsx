import React from 'react';
import { Info } from 'lucide-react';

export const DemoBanner: React.FC = () => (
  <div
    role="note"
    aria-label="Prototype demonstration notice"
    className="bg-saffron-50 border-b border-saffron-200 text-saffron-700 text-xs"
  >
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-1.5 flex items-center justify-center gap-2 text-center">
      <Info className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>
        <strong>Academic Prototype — Simulated Data:</strong> Coimbatore pilot demonstration only.
        Not affiliated with or integrated with any official government body. For real emergencies,
        contact official emergency services.
      </span>
    </div>
  </div>
);
