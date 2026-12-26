import React, { useState } from 'react';
import {
  Check,
  Copy,
  Eye,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  ShieldCheck,
  X,
} from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import { getAttachmentSignedUrl } from '../services/issueService';
import type {
  AttachmentSignedUrlResponse,
  CitizenAttachmentSummary,
} from '../types/issue';
import { formatDateTime } from '../utils/issueDisplay';

interface PrivateEvidenceSectionProps {
  issueId: string;
  items: CitizenAttachmentSummary[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  fetchSignedUrl?: (
    issueId: string,
    attachmentId: string
  ) => Promise<AttachmentSignedUrlResponse>;
}

interface ActivePreview {
  attachment: CitizenAttachmentSummary;
  signedUrl: string | null;
  expiresInSeconds: number | null;
  loading: boolean;
  error: string | null;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const PrivateEvidenceSection: React.FC<PrivateEvidenceSectionProps> = ({
  issueId,
  items,
  loading,
  error,
  onRetry,
  fetchSignedUrl = getAttachmentSignedUrl,
}) => {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [preview, setPreview] = useState<ActivePreview | null>(null);

  const requestSignedPreview = async (attachment: CitizenAttachmentSummary) => {
    setPreview({
      attachment,
      signedUrl: null,
      expiresInSeconds: null,
      loading: true,
      error: null,
    });

    try {
      const res = await fetchSignedUrl(issueId, attachment.id);
      setPreview({
        attachment,
        signedUrl: res.signed_url,
        expiresInSeconds: res.expires_in_seconds,
        loading: false,
        error: null,
      });
    } catch (err: unknown) {
      setPreview({
        attachment,
        signedUrl: null,
        expiresInSeconds: null,
        loading: false,
        error:
          err instanceof Error
            ? err.message
            : 'Unable to generate a temporary link for this photo.',
      });
    }
  };

  const closePreview = () => {
    // Drop signed URL immediately when closing — never persisted in browser storage
    setPreview(null);
  };

  const copyHash = async (attachment: CitizenAttachmentSummary) => {
    try {
      await navigator.clipboard.writeText(attachment.sha256_hash);
      setCopiedId(attachment.id);
      window.setTimeout(() => {
        setCopiedId((current) => (current === attachment.id ? null : current));
      }, 2000);
    } catch {
      // Clipboard API unavailable in restricted contexts; full hash remains selectable
    }
  };

  if (loading) return <LoadingState label="Loading evidence metadata..." />;

  if (error) {
    return (
      <div className="space-y-3">
        <ErrorBanner title="Could not load evidence attachments" message={error} />
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try Again
        </Button>
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="py-6 text-center text-sm text-navy-500">
        No private evidence photos were attached to this report.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-xs text-navy-600 bg-navy-50/70 border border-navy-100 rounded-lg px-3 py-2">
        <ShieldCheck className="w-4 h-4 text-civicteal-600 shrink-0" aria-hidden="true" />
        <span>
          Photos are stored privately. Temporary view links expire automatically and are requested
          only when you click <strong>View Photo</strong>.
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4">
        {items.map((att, idx) => (
          <div
            key={att.id}
            className="rounded-lg border border-navy-100 bg-white p-4 flex flex-col sm:flex-row sm:items-start justify-between gap-4"
          >
            <div className="space-y-2.5 min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <ImageIcon className="w-4 h-4 text-navy-500 shrink-0" aria-hidden="true" />
                <span className="text-sm font-semibold text-navy-900">
                  Evidence Photo #{idx + 1}
                </span>
                <Badge tone="slate">{att.mime_type}</Badge>
                <Badge tone={att.exif_available ? 'teal' : 'slate'}>
                  {att.exif_available ? 'EXIF metadata present' : 'EXIF not available'}
                </Badge>
              </div>

              <dl className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-2 text-xs">
                <div>
                  <dt className="text-navy-500">File size</dt>
                  <dd className="font-medium text-navy-900 mt-0.5">
                    {formatBytes(att.file_size_bytes)}
                  </dd>
                </div>
                <div>
                  <dt className="text-navy-500">Dimensions</dt>
                  <dd className="font-medium text-navy-900 mt-0.5">
                    {att.width_px && att.height_px
                      ? `${att.width_px} × ${att.height_px} px`
                      : 'Not recorded'}
                  </dd>
                </div>
                <div className="col-span-2 sm:col-span-1">
                  <dt className="text-navy-500">Uploaded</dt>
                  <dd className="font-medium text-navy-900 mt-0.5">
                    {formatDateTime(att.created_at)}
                  </dd>
                </div>
              </dl>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="text-navy-500 font-medium">SHA-256:</span>
                <code
                  className="font-mono text-[11px] bg-navy-50 border border-navy-100 px-2 py-0.5 rounded text-navy-800 break-all"
                  title={att.sha256_hash}
                >
                  {att.sha256_hash.slice(0, 16)}…{att.sha256_hash.slice(-8)}
                </code>
                <button
                  type="button"
                  onClick={() => void copyHash(att)}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-civicteal-700 hover:underline"
                >
                  {copiedId === att.id ? (
                    <>
                      <Check className="w-3 h-3" aria-hidden="true" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="w-3 h-3" aria-hidden="true" />
                      Copy full hash
                    </>
                  )}
                </button>
              </div>
            </div>

            <div className="shrink-0">
              <Button
                variant="outline"
                size="sm"
                onClick={() => void requestSignedPreview(att)}
              >
                <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                View Photo
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* On-demand modal preview */}
      {preview && (
        <div
          className="fixed inset-0 z-50 bg-navy-950/70 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Private evidence image preview"
          onClick={closePreview}
        >
          <div
            className="bg-white rounded-xl border border-navy-200 max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-navy-100">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-navy-900">Private Evidence Preview</p>
                <p className="text-xs text-navy-500">
                  {preview.attachment.mime_type} • {formatBytes(preview.attachment.file_size_bytes)}
                  {preview.expiresInSeconds
                    ? ` • Link expires in ${Math.round(preview.expiresInSeconds / 60)} min`
                    : ''}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={preview.loading}
                  onClick={() => void requestSignedPreview(preview.attachment)}
                >
                  <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                  Refresh Link
                </Button>
                <button
                  type="button"
                  onClick={closePreview}
                  aria-label="Close preview"
                  className="p-1.5 rounded-lg text-navy-500 hover:text-navy-900 hover:bg-navy-50"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="p-4 flex-1 overflow-auto flex items-center justify-center bg-navy-50/40 min-h-[240px]">
              {preview.loading && (
                <div className="flex items-center gap-2 text-sm text-navy-600">
                  <Loader2 className="w-4 h-4 animate-spin text-saffron-500" aria-hidden="true" />
                  Generating secure temporary link...
                </div>
              )}

              {!preview.loading && preview.error && (
                <div className="max-w-md w-full space-y-3">
                  <ErrorBanner title="Preview unavailable" message={preview.error} />
                  <div className="text-center">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void requestSignedPreview(preview.attachment)}
                    >
                      Request Fresh Link
                    </Button>
                  </div>
                </div>
              )}

              {!preview.loading && !preview.error && preview.signedUrl && (
                <img
                  src={preview.signedUrl}
                  alt="Submitted civic issue evidence"
                  className="max-h-[68vh] w-auto rounded-lg object-contain border border-navy-100 bg-white"
                  onError={() =>
                    setPreview((curr) =>
                      curr
                        ? {
                            ...curr,
                            signedUrl: null,
                            error:
                              'This temporary link may have expired or could not be loaded. Click "Request Fresh Link" to try again.',
                          }
                        : null
                    )
                  }
                />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
