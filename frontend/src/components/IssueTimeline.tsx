import React from 'react';
import { ArrowRight, Clock, Lock } from 'lucide-react';
import { Badge } from './Badge';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import { Button } from './Button';
import { formatDateTime, getStatusDisplay } from '../utils/issueDisplay';

export interface IssueTimelineItem {
  id: string;
  from_status: string | null;
  to_status: string;
  public_note: string | null;
  internal_note?: string | null;
  created_at: string;
}

interface IssueTimelineProps {
  items: IssueTimelineItem[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export const IssueTimeline: React.FC<IssueTimelineProps> = ({
  items,
  loading,
  error,
  onRetry,
}) => {
  if (loading) return <LoadingState label="Loading status timeline..." />;

  if (error) {
    return (
      <div className="space-y-3">
        <ErrorBanner title="Could not load status timeline" message={error} />
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try Again
        </Button>
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="py-6 text-center text-sm text-navy-500">
        No status timeline entries have been recorded yet for this report.
      </div>
    );
  }

  return (
    <ol className="relative border-l border-navy-200 ml-2.5 space-y-5 pl-6">
      {items.map((entry, idx) => {
        const toMeta = getStatusDisplay(entry.to_status);
        const fromMeta = entry.from_status ? getStatusDisplay(entry.from_status) : null;
        const isLatest = idx === items.length - 1;

        return (
          <li key={entry.id} className="relative">
            <span
              className={`absolute -left-[31px] top-1.5 w-3 h-3 rounded-full border-2 border-white ${
                isLatest ? 'bg-civicteal-600 ring-2 ring-civicteal-100' : 'bg-navy-400'
              }`}
              aria-hidden="true"
            />
            <div className="flex flex-wrap items-center gap-2">
              {fromMeta ? (
                <>
                  <Badge tone={fromMeta.tone}>{fromMeta.label}</Badge>
                  <ArrowRight className="w-3.5 h-3.5 text-navy-400" aria-hidden="true" />
                  <Badge tone={toMeta.tone}>{toMeta.label}</Badge>
                </>
              ) : (
                <Badge tone={toMeta.tone}>{toMeta.label}</Badge>
              )}
              <span className="inline-flex items-center gap-1 text-xs text-navy-500">
                <Clock className="w-3 h-3" aria-hidden="true" />
                {formatDateTime(entry.created_at)}
              </span>
            </div>
            {entry.public_note && (
              <p className="mt-1.5 text-xs text-navy-700 leading-relaxed bg-navy-50/60 border border-navy-100 rounded-md px-3 py-2">
                {entry.public_note}
              </p>
            )}
            {entry.internal_note && (
              <div className="mt-1.5 text-xs text-amber-900 leading-relaxed bg-amber-50 border border-amber-200 rounded-md px-3 py-2">
                <span className="inline-flex items-center gap-1 font-semibold mr-1.5">
                  <Lock className="w-3 h-3" aria-hidden="true" />
                  Internal Note:
                </span>
                {entry.internal_note}
              </div>
            )}
          </li>
        );
      })}
    </ol>
  );
};
