import React, { useState } from 'react';
import { Loader2, MessageSquare, Send } from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import { sendIssueMessage } from '../services/issueService';
import type { IssueMessage } from '../types/issue';
import { formatDateTime } from '../utils/issueDisplay';

interface IssueMessagesSectionProps {
  issueId: string;
  items: IssueMessage[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onMessageSent: () => Promise<void>;
}

const MAX_MESSAGE_LENGTH = 5000;

export const IssueMessagesSection: React.FC<IssueMessagesSectionProps> = ({
  issueId,
  items,
  loading,
  error,
  onRetry,
  onMessageSent,
}) => {
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [sendSuccess, setSendSuccess] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (sending) return;

    const trimmed = draft.trim();
    if (!trimmed) {
      setSendError('Please enter a message before sending.');
      return;
    }

    setSending(true);
    setSendError(null);
    setSendSuccess(null);

    try {
      await sendIssueMessage(issueId, trimmed);
      setDraft('');
      setSendSuccess('Your message has been sent to the issue record.');
      await onMessageSent();
    } catch (err: unknown) {
      setSendError(
        err instanceof Error ? err.message : 'Unable to send your message. Please try again.'
      );
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-5">
      {loading && <LoadingState label="Loading conversation..." />}

      {!loading && error && (
        <div className="space-y-3">
          <ErrorBanner title="Could not load messages" message={error} />
          <Button variant="outline" size="sm" onClick={onRetry}>
            Try Again
          </Button>
        </div>
      )}

      {!loading && !error && items.length === 0 && (
        <div className="py-6 text-center space-y-1">
          <MessageSquare className="w-6 h-6 text-navy-300 mx-auto" aria-hidden="true" />
          <p className="text-sm text-navy-600 font-medium">No public messages yet</p>
          <p className="text-xs text-navy-500">
            Use the box below to share a clarification or update with the assigned department.
          </p>
        </div>
      )}

      {!loading && !error && items.length > 0 && (
        <ul className="space-y-3">
          {items.map((msg) => (
            <li
              key={msg.id}
              className={`rounded-lg border px-4 py-3 text-sm ${
                msg.is_own_message
                  ? 'bg-civicteal-50/50 border-civicteal-100 ml-0 sm:ml-8'
                  : 'bg-navy-50/60 border-navy-100 mr-0 sm:mr-8'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                <Badge tone={msg.is_own_message ? 'teal' : 'navy'}>
                  {msg.is_own_message ? 'You (Citizen)' : msg.sender_role_label}
                </Badge>
                <span className="text-xs text-navy-500">{formatDateTime(msg.created_at)}</span>
              </div>
              <p className="text-navy-800 whitespace-pre-line leading-relaxed">
                {msg.message_text}
              </p>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={(e) => void handleSubmit(e)} className="pt-4 border-t border-navy-100 space-y-3">
        <div>
          <label
            htmlFor="citizen-message-input"
            className="block text-xs font-semibold text-navy-800 mb-1.5"
          >
            Send a public update or reply
          </label>
          <textarea
            id="citizen-message-input"
            rows={3}
            maxLength={MAX_MESSAGE_LENGTH}
            value={draft}
            disabled={sending}
            onChange={(e) => {
              setDraft(e.target.value);
              if (sendError) setSendError(null);
              if (sendSuccess) setSendSuccess(null);
            }}
            placeholder="Write a clear message for the assigned department (do not include sensitive passwords or ID numbers)..."
            className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 placeholder:text-navy-400 focus:outline-none focus:ring-2 focus:ring-civicteal-500/40 focus:border-civicteal-500 disabled:bg-navy-50"
          />
          <div className="flex justify-between items-center mt-1 text-[11px] text-navy-500">
            <span>Public message visible only to you and authorised department staff.</span>
            <span>
              {draft.length} / {MAX_MESSAGE_LENGTH}
            </span>
          </div>
        </div>

        {sendError && <ErrorBanner title="Message not sent" message={sendError} />}
        {sendSuccess && (
          <p
            role="status"
            className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-100 rounded-lg px-3 py-2"
          >
            {sendSuccess}
          </p>
        )}

        <div className="flex justify-end">
          <Button type="submit" variant="primary" size="sm" disabled={sending || !draft.trim()}>
            {sending ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                Sending...
              </>
            ) : (
              <>
                <Send className="w-3.5 h-3.5" aria-hidden="true" />
                Send Message
              </>
            )}
          </Button>
        </div>
      </form>
    </div>
  );
};
