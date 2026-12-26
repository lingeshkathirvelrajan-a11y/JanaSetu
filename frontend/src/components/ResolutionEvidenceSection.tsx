import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Eye,
  ImagePlus,
  Info,
  Loader2,
  Maximize2,
  RefreshCw,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { Card, CardContent, CardHeader } from './Card';
import { ErrorBanner, LoadingState } from './FeedbackStates';
import {
  getGovAttachmentSignedUrl,
  getResolutionEvidenceSignedUrl,
  listResolutionEvidence,
  listVerificationHistory,
  submitResolutionEvidence,
  submitVerificationDecision,
} from '../services/govService';
import type { CitizenAttachmentSummary } from '../types/issue';
import type {
  EvidenceCvSignals,
  ResolutionEvidence,
  VerificationChecklist,
  VerificationDecision,
  VerificationRecord,
} from '../types/gov';
import { formatDateTime } from '../utils/issueDisplay';

interface ResolutionEvidenceSectionProps {
  issueId: string;
  issueStatus: string;
  currentUserId: string | null;
  beforeAttachments: CitizenAttachmentSummary[];
  canSubmitEvidence: boolean;
  canVerify: boolean;
  onIssueUpdated: () => Promise<void>;
}

const MAX_UPLOAD_MB = 5;
const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;
const ALLOWED_MIME = new Set(['image/jpeg', 'image/png', 'image/webp']);
const ALLOWED_EXT = /\.(jpe?g|png|webp)$/i;

const CHECKLIST_FIELDS: Array<{ key: keyof VerificationChecklist; label: string }> = [
  { key: 'location_matches_report', label: 'Location matches the original report' },
  { key: 'work_appears_complete', label: 'Reported repair work appears complete' },
  { key: 'evidence_is_clear', label: 'Evidence photo is clear and inspectable' },
  { key: 'no_safety_hazard_remaining', label: 'No safety hazard appears to remain' },
  { key: 'cv_advisory_reviewed', label: 'Automated CV & hash advisories were reviewed' },
];

const DEFAULT_CV_STATEMENT =
  'Computer-vision analysis provides preliminary technical signals only. It cannot establish that the reported repair or resolution work was genuinely completed. All findings require independent human verification.';

function fmtBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function fmtNum(val: number | null | undefined, digits = 2): string {
  if (typeof val !== 'number' || Number.isNaN(val)) return 'Not available';
  return val.toFixed(digits);
}

function fmtBoolFlag(val: boolean | null | undefined): string {
  if (typeof val !== 'boolean') return 'Not available';
  return val ? 'Yes' : 'No';
}

function decisionMeta(decision: VerificationDecision): {
  label: string;
  tone: 'teal' | 'saffron' | 'red';
} {
  if (decision === 'approved') return { label: 'Approved', tone: 'teal' };
  if (decision === 'needs_rework') return { label: 'Needs Rework', tone: 'saffron' };
  return { label: 'Rejected', tone: 'red' };
}

export const ResolutionEvidenceSection: React.FC<ResolutionEvidenceSectionProps> = ({
  issueId,
  issueStatus,
  currentUserId,
  beforeAttachments,
  canSubmitEvidence,
  canVerify,
  onIssueUpdated,
}) => {
  // Evidence list & verification history
  const [evidenceItems, setEvidenceItems] = useState<ResolutionEvidence[]>([]);
  const [evLoading, setEvLoading] = useState(true);
  const [evError, setEvError] = useState<string | null>(null);

  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [verLoading, setVerLoading] = useState(true);
  const [verError, setVerError] = useState<string | null>(null);

  // Upload form
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [workSummary, setWorkSummary] = useState('');
  const [capturedAt, setCapturedAt] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadErr, setUploadErr] = useState<string | null>(null);
  const [uploadOk, setUploadOk] = useState<string | null>(null);

  // Ephemeral signed-URL modal preview (never stored in localStorage/sessionStorage)
  const [modalPreview, setModalPreview] = useState<{
    label: string;
    url: string | null;
    expiresIn: number | null;
    loading: boolean;
    error: string | null;
    reload: () => Promise<void>;
  } | null>(null);

  // Ephemeral before-and-after side-by-side comparison
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareEvidenceId, setCompareEvidenceId] = useState('');
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareBeforeUrl, setCompareBeforeUrl] = useState<string | null>(null);
  const [compareAfterUrl, setCompareAfterUrl] = useState<string | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);

  // Verification form
  const [verifyEvidenceId, setVerifyEvidenceId] = useState('');
  const [decision, setDecision] = useState<VerificationDecision>('approved');
  const [remarks, setRemarks] = useState('');
  const [checklist, setChecklist] = useState<VerificationChecklist>({
    location_matches_report: true,
    work_appears_complete: true,
    evidence_is_clear: true,
    no_safety_hazard_remaining: true,
    cv_advisory_reviewed: true,
  });
  const [verifying, setVerifying] = useState(false);
  const [verifyErr, setVerifyErr] = useState<string | null>(null);
  const [verifyOk, setVerifyOk] = useState<string | null>(null);

  const loadEvidence = useCallback(async () => {
    setEvLoading(true);
    setEvError(null);
    try {
      const res = await listResolutionEvidence(issueId);
      setEvidenceItems(res.items);
      if (res.items.length > 0) {
        const latestId = res.items[res.items.length - 1].id;
        setVerifyEvidenceId((prev) => prev || latestId);
        setCompareEvidenceId((prev) => prev || latestId);
      }
    } catch (err: unknown) {
      setEvError(err instanceof Error ? err.message : 'Unable to load resolution evidence.');
    } finally {
      setEvLoading(false);
    }
  }, [issueId]);

  const loadHistory = useCallback(async () => {
    setVerLoading(true);
    setVerError(null);
    try {
      const res = await listVerificationHistory(issueId);
      setVerifications(res.items);
    } catch (err: unknown) {
      setVerError(err instanceof Error ? err.message : 'Unable to load verification history.');
    } finally {
      setVerLoading(false);
    }
  }, [issueId]);

  useEffect(() => {
    void loadEvidence();
    void loadHistory();
  }, [loadEvidence, loadHistory]);

  // Cleanup local preview blob URL on unmount or replacement
  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const clearSelectedFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setSelectedFile(null);
    setFileError(null);
    if (fileRef.current) fileRef.current.value = '';
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    setFileError(null);
    setUploadErr(null);
    if (!file) {
      clearSelectedFile();
      return;
    }
    if (!ALLOWED_MIME.has(file.type) || !ALLOWED_EXT.test(file.name)) {
      clearSelectedFile();
      setFileError('Only JPEG, PNG, and WebP image files are supported.');
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      clearSelectedFile();
      setFileError(`File exceeds the ${MAX_UPLOAD_MB} MB maximum size limit.`);
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (uploading) return;
    if (!selectedFile) {
      setUploadErr('Select a JPEG, PNG, or WebP evidence image first.');
      return;
    }
    const cleanSummary = workSummary.trim();
    if (cleanSummary.length < 5) {
      setUploadErr('Work summary must be at least 5 characters.');
      return;
    }

    setUploading(true);
    setUploadErr(null);
    setUploadOk(null);
    try {
      const isoCaptured = capturedAt ? new Date(capturedAt).toISOString() : undefined;
      const created = await submitResolutionEvidence(
        issueId,
        selectedFile,
        cleanSummary,
        isoCaptured
      );
      clearSelectedFile();
      setWorkSummary('');
      setCapturedAt('');
      setVerifyEvidenceId(created.id);
      setCompareEvidenceId(created.id);
      setUploadOk('Resolution evidence uploaded privately with advisory analysis recorded.');
      await loadEvidence();
    } catch (err: unknown) {
      setUploadErr(err instanceof Error ? err.message : 'Unable to upload resolution evidence.');
    } finally {
      setUploading(false);
    }
  };

  const openEvidenceModal = async (ev: ResolutionEvidence, idx: number) => {
    const reload = async () => {
      setModalPreview({
        label: `Resolution Evidence #${idx + 1}`,
        url: null,
        expiresIn: null,
        loading: true,
        error: null,
        reload,
      });
      try {
        const res = await getResolutionEvidenceSignedUrl(issueId, ev.id);
        setModalPreview({
          label: `Resolution Evidence #${idx + 1}`,
          url: res.signed_url,
          expiresIn: res.expires_in_seconds,
          loading: false,
          error: null,
          reload,
        });
      } catch (err: unknown) {
        setModalPreview({
          label: `Resolution Evidence #${idx + 1}`,
          url: null,
          expiresIn: null,
          loading: false,
          error: err instanceof Error ? err.message : 'Unable to load temporary image link.',
          reload,
        });
      }
    };
    await reload();
  };

  const loadComparison = async (evId: string) => {
    if (!evId) return;
    setCompareOpen(true);
    setCompareLoading(true);
    setCompareError(null);
    setCompareBeforeUrl(null);
    setCompareAfterUrl(null);
    try {
      const [beforeRes, afterRes] = await Promise.all([
        beforeAttachments.length > 0
          ? getGovAttachmentSignedUrl(issueId, beforeAttachments[0].id)
          : Promise.resolve(null),
        getResolutionEvidenceSignedUrl(issueId, evId),
      ]);
      setCompareBeforeUrl(beforeRes ? beforeRes.signed_url : null);
      setCompareAfterUrl(afterRes.signed_url);
    } catch (err: unknown) {
      setCompareError(
        err instanceof Error ? err.message : 'Unable to load comparison photos.'
      );
    } finally {
      setCompareLoading(false);
    }
  };

  const closeComparison = () => {
    setCompareOpen(false);
    setCompareBeforeUrl(null);
    setCompareAfterUrl(null);
    setCompareError(null);
  };

  const handleVerifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (verifying) return;
    const targetEv = evidenceItems.find((ev) => ev.id === verifyEvidenceId);
    if (!targetEv) {
      setVerifyErr('Select a resolution evidence record to review.');
      return;
    }
    const cleanRemarks = remarks.trim();
    if (cleanRemarks.length < 5) {
      setVerifyErr('Remarks must be at least 5 characters.');
      return;
    }
    const targetStatusLabel = decision === 'approved' ? 'Resolved' : 'In Progress';
    const confirmed = window.confirm(
      `Submit verification decision "${decisionMeta(decision).label}"? This will transition the issue to "${targetStatusLabel}".`
    );
    if (!confirmed) return;

    setVerifying(true);
    setVerifyErr(null);
    setVerifyOk(null);
    try {
      const res = await submitVerificationDecision(issueId, {
        evidence_id: targetEv.id,
        decision,
        remarks: cleanRemarks,
        checklist_json: checklist,
      });
      setRemarks('');
      setVerifyOk(
        `Decision "${decisionMeta(decision).label}" recorded. Issue transitioned from ${res.previous_status} to ${res.new_status}.`
      );
      await Promise.all([loadHistory(), loadEvidence(), onIssueUpdated()]);
    } catch (err: unknown) {
      setVerifyErr(
        err instanceof Error ? err.message : 'Unable to submit verification decision.'
      );
    } finally {
      setVerifying(false);
    }
  };

  const renderHashReuseNotice = (signals: EvidenceCvSignals | null) => {
    const anyMatch = Boolean(signals?.any_hash_reuse_detected);
    const beforeMatch = Boolean(signals?.before_evidence_hash_match);
    const prevResMatch = Boolean(signals?.previous_resolution_evidence_hash_match);

    if (anyMatch) {
      return (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950 space-y-1.5">
          <p className="font-semibold flex items-center gap-1.5">
            <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" aria-hidden="true" />
            An identical image file was previously submitted. This requires human review and is
            not proof of misconduct.
          </p>
          <div className="flex flex-wrap gap-1.5">
            {beforeMatch && (
              <Badge tone="saffron">Previously submitted before-evidence image</Badge>
            )}
            {prevResMatch && (
              <Badge tone="saffron">Previously submitted resolution-evidence image</Badge>
            )}
          </div>
        </div>
      );
    }
    return (
      <p className="text-xs text-civicteal-800 bg-civicteal-50/60 border border-civicteal-100 rounded-md px-2.5 py-1.5 flex items-center gap-1.5">
        <ShieldCheck className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        No exact SHA-256 match was detected.
      </p>
    );
  };

  const renderCvPanel = (signals: EvidenceCvSignals | null) => {
    const status = signals?.cv_analysis_status ?? 'unavailable';
    const warnings = Array.isArray(signals?.advisory_warnings) ? signals.advisory_warnings : [];
    const statement = signals?.advisory_statement || DEFAULT_CV_STATEMENT;

    return (
      <div className="rounded-lg border border-navy-100 bg-navy-50/40 p-3 space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-navy-900">OpenCV Advisory Analysis</span>
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={status === 'completed' ? 'teal' : 'slate'}>Status: {status}</Badge>
            {signals?.analysis_version && (
              <Badge tone="slate">{signals.analysis_version}</Badge>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="bg-white rounded border border-navy-100 p-2.5 space-y-1">
            <p className="font-semibold text-navy-800">Image Quality</p>
            <p className="text-navy-600">
              Sharpness: <span className="font-mono text-navy-900">{fmtNum(signals?.image_sharpness_score)}</span>
            </p>
            <p className="text-navy-600">
              Blur advisory: <span className="font-medium text-navy-900">{signals?.blur_advisory || 'Not available'}</span>
            </p>
          </div>
          <div className="bg-white rounded border border-navy-100 p-2.5 space-y-1">
            <p className="font-semibold text-navy-800">Lighting &amp; Visibility</p>
            <p className="text-navy-600">
              Luminance: <span className="font-mono text-navy-900">{fmtNum(signals?.mean_luminance)}</span>
            </p>
            <p className="text-navy-600">
              Brightness: <span className="font-medium text-navy-900">{signals?.brightness_advisory || 'Not available'}</span>
            </p>
            <p className="text-navy-600">
              Contrast std: <span className="font-mono text-navy-900">{fmtNum(signals?.contrast_std)}</span>
            </p>
            <p className="text-navy-600">
              Low contrast: <span className="font-medium text-navy-900">{fmtBoolFlag(signals?.low_contrast_detected)}</span>
              {' • '}Blank: <span className="font-medium text-navy-900">{fmtBoolFlag(signals?.blank_image_suspected)}</span>
            </p>
          </div>
          <div className="bg-white rounded border border-navy-100 p-2.5 space-y-1">
            <p className="font-semibold text-navy-800">Before-and-After Analysis</p>
            <p className="text-navy-600">
              Available: <span className="font-medium text-navy-900">{fmtBoolFlag(signals?.image_comparison_available)}</span>
            </p>
            <p className="text-navy-600">
              Histogram corr: <span className="font-mono text-navy-900">{fmtNum(signals?.histogram_correlation, 4)}</span>
            </p>
            <p className="text-navy-600">
              Grayscale diff: <span className="font-mono text-navy-900">{fmtNum(signals?.mean_abs_grayscale_diff)}</span>
            </p>
            <p className="text-navy-600">
              Visual diff: <span className="font-medium text-navy-900">{fmtBoolFlag(signals?.visual_difference_detected)}</span>
            </p>
          </div>
        </div>

        {warnings.length > 0 && (
          <ul className="space-y-1 text-amber-900 bg-amber-50 border border-amber-200 rounded px-3 py-2">
            {warnings.map((w, i) => (
              <li key={i}>• {w}</li>
            ))}
          </ul>
        )}

        <p className="text-[11px] text-navy-600 flex items-start gap-1.5">
          <Info className="w-3.5 h-3.5 mt-0.5 shrink-0 text-navy-500" aria-hidden="true" />
          <span>{statement}</span>
        </p>
      </div>
    );
  };

  const canUploadNow =
    canSubmitEvidence && (issueStatus === 'assigned' || issueStatus === 'in_progress');
  const selectedVerifyEv = evidenceItems.find((ev) => ev.id === verifyEvidenceId);
  const isSelfUploadSelected = Boolean(
    currentUserId && selectedVerifyEv && selectedVerifyEv.submitted_by === currentUserId
  );

  return (
    <div className="space-y-6">
      {/* 1. Evidence Upload + Gallery + Before/After */}
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
            <ImagePlus className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
            Resolution Evidence &amp; Advisory Analysis ({evidenceItems.length})
          </h2>
          {evidenceItems.length > 0 && (
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                compareOpen
                  ? closeComparison()
                  : void loadComparison(compareEvidenceId || evidenceItems[evidenceItems.length - 1].id)
              }
            >
              <Maximize2 className="w-3.5 h-3.5" aria-hidden="true" />
              {compareOpen ? 'Close Comparison' : 'Before / After Viewer'}
            </Button>
          )}
        </CardHeader>

        <CardContent className="space-y-5">
          {/* Upload form */}
          {canUploadNow && (
            <form
              onSubmit={handleUploadSubmit}
              className="rounded-lg border border-civicteal-100 bg-civicteal-50/30 p-4 space-y-3"
            >
              <p className="text-xs font-semibold text-navy-900">
                Submit Resolution Evidence (JPEG, PNG, or WebP • Max 5 MB)
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <label htmlFor="res-ev-file" className="block text-navy-700 font-medium mb-1">
                    After-work photo *
                  </label>
                  <input
                    id="res-ev-file"
                    ref={fileRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                    disabled={uploading}
                    onChange={handleFileChange}
                    className="w-full text-xs text-navy-700 file:mr-2 file:py-1.5 file:px-3 file:rounded file:border-0 file:text-xs file:font-semibold file:bg-navy-900 file:text-white"
                  />
                  {fileError && <p className="text-red-700 mt-1">{fileError}</p>}
                  {selectedFile && (
                    <div className="mt-2 flex items-center gap-2">
                      {previewUrl && (
                        <img
                          src={previewUrl}
                          alt="Selected evidence preview"
                          className="w-16 h-12 object-cover rounded border border-navy-200"
                        />
                      )}
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-medium text-navy-900">{selectedFile.name}</p>
                        <p className="text-navy-500">{fmtBytes(selectedFile.size)}</p>
                      </div>
                      <button
                        type="button"
                        onClick={clearSelectedFile}
                        aria-label="Remove selected file"
                        className="p-1 text-navy-500 hover:text-red-700"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  )}
                </div>

                <div>
                  <label htmlFor="res-ev-date" className="block text-navy-700 font-medium mb-1">
                    Declared capture date/time (optional)
                  </label>
                  <input
                    id="res-ev-date"
                    type="datetime-local"
                    value={capturedAt}
                    disabled={uploading}
                    onChange={(e) => setCapturedAt(e.target.value)}
                    className="w-full rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs bg-white"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="res-ev-summary" className="block text-xs text-navy-700 font-medium mb-1">
                  Work summary * ({workSummary.length}/2000)
                </label>
                <textarea
                  id="res-ev-summary"
                  rows={2}
                  maxLength={2000}
                  disabled={uploading}
                  value={workSummary}
                  onChange={(e) => setWorkSummary(e.target.value)}
                  placeholder="Describe the repair or corrective action completed..."
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-xs bg-white"
                />
              </div>

              {uploadErr && <ErrorBanner title="Upload failed" message={uploadErr} />}
              {uploadOk && (
                <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-200 rounded px-3 py-2 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
                  {uploadOk}
                </p>
              )}

              <div className="flex justify-end">
                <Button type="submit" size="sm" disabled={uploading || !selectedFile}>
                  {uploading ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      Uploading &amp; Analyzing...
                    </>
                  ) : (
                    'Upload Resolution Evidence'
                  )}
                </Button>
              </div>
            </form>
          )}

          {/* Side-by-side Before / After Viewer */}
          {compareOpen && (
            <div className="rounded-lg border border-navy-200 bg-navy-50/40 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-navy-900">
                  Before &amp; After Side-by-Side Viewer (Temporary Signed Links)
                </p>
                {evidenceItems.length > 1 && (
                  <select
                    aria-label="Choose resolution evidence"
                    value={compareEvidenceId}
                    onChange={(e) => {
                      setCompareEvidenceId(e.target.value);
                      void loadComparison(e.target.value);
                    }}
                    className="rounded border border-navy-200 bg-white px-2 py-1 text-xs"
                  >
                    {evidenceItems.map((ev, i) => (
                      <option key={ev.id} value={ev.id}>
                        After #{i + 1} ({formatDateTime(ev.created_at)})
                      </option>
                    ))}
                  </select>
                )}
              </div>

              {compareLoading && <LoadingState label="Generating temporary signed links..." />}
              {compareError && <ErrorBanner title="Comparison unavailable" message={compareError} />}

              {!compareLoading && !compareError && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-white rounded-lg border border-navy-100 p-2.5 space-y-2">
                    <Badge tone="navy">Before (Citizen Report)</Badge>
                    {compareBeforeUrl ? (
                      <img
                        src={compareBeforeUrl}
                        alt="Before citizen evidence"
                        className="w-full max-h-72 object-contain rounded bg-navy-50"
                      />
                    ) : (
                      <p className="text-xs text-navy-500 py-14 text-center">
                        No original citizen photo was attached to this issue.
                      </p>
                    )}
                  </div>
                  <div className="bg-white rounded-lg border border-navy-100 p-2.5 space-y-2">
                    <Badge tone="teal">After (Resolution Evidence)</Badge>
                    {compareAfterUrl ? (
                      <img
                        src={compareAfterUrl}
                        alt="After resolution evidence"
                        className="w-full max-h-72 object-contain rounded bg-navy-50"
                      />
                    ) : (
                      <p className="text-xs text-navy-500 py-14 text-center">
                        Resolution photo unavailable.
                      </p>
                    )}
                  </div>
                </div>
              )}
              <p className="text-[11px] text-navy-500">
                Visual differences alone do not prove completed repair. Independent human review is required.
              </p>
            </div>
          )}

          {/* Evidence Gallery */}
          {evLoading && <LoadingState label="Loading resolution evidence..." />}
          {!evLoading && evError && (
            <div className="space-y-2">
              <ErrorBanner title="Could not load evidence" message={evError} />
              <Button variant="outline" size="sm" onClick={() => void loadEvidence()}>
                Try Again
              </Button>
            </div>
          )}
          {!evLoading && !evError && evidenceItems.length === 0 && (
            <p className="text-xs text-navy-500 text-center py-6">
              No resolution evidence has been submitted for this issue yet.
            </p>
          )}
          {!evLoading && !evError && evidenceItems.length > 0 && (
            <div className="space-y-4">
              {evidenceItems.map((ev, idx) => (
                <div
                  key={ev.id}
                  className="rounded-lg border border-navy-100 bg-white p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-navy-900">
                          Evidence #{idx + 1}
                        </span>
                        <Badge tone="slate">{ev.mime_type}</Badge>
                        <Badge tone="slate">{fmtBytes(ev.file_size_bytes)}</Badge>
                        <Badge tone={ev.exif_available ? 'teal' : 'slate'}>
                          {ev.exif_available ? 'EXIF present' : 'EXIF not available'}
                        </Badge>
                      </div>
                      <p className="text-xs text-navy-600">
                        Submitted by <strong>{ev.submitted_by_name || 'Department Staff'}</strong> •{' '}
                        {formatDateTime(ev.created_at)}
                        {ev.width_px && ev.height_px ? ` • ${ev.width_px}×${ev.height_px} px` : ''}
                      </p>
                      <p className="text-sm text-navy-800 pt-1">{ev.work_summary}</p>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void openEvidenceModal(ev, idx)}
                    >
                      <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                      View Photo
                    </Button>
                  </div>

                  {renderHashReuseNotice(ev.cv_signals)}
                  {renderCvPanel(ev.cv_signals)}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* 2. Independent Verification Form (only when authorized & pending_verification) */}
      {canVerify && issueStatus === 'pending_verification' && evidenceItems.length > 0 && (
        <Card className="border-civicteal-200">
          <CardHeader>
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
              <ClipboardCheck className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
              Independent Human Verification
            </h2>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleVerifySubmit} className="space-y-4 text-xs">
              <div>
                <label htmlFor="verify-ev-select" className="block font-medium text-navy-800 mb-1">
                  Evidence record to review
                </label>
                <select
                  id="verify-ev-select"
                  value={verifyEvidenceId}
                  onChange={(e) => setVerifyEvidenceId(e.target.value)}
                  className="w-full rounded-lg border border-navy-200 px-2.5 py-2 text-xs bg-white"
                >
                  {evidenceItems.map((ev, idx) => (
                    <option key={ev.id} value={ev.id}>
                      Evidence #{idx + 1} — {ev.work_summary.slice(0, 60)} ({formatDateTime(ev.created_at)})
                    </option>
                  ))}
                </select>
                {isSelfUploadSelected && (
                  <p className="mt-1.5 text-amber-900 bg-amber-50 border border-amber-200 rounded px-2.5 py-1.5">
                    You uploaded this evidence record. Independent verification requires a different
                    authorized verifier (backend enforces HTTP 403).
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <p className="font-semibold text-navy-800">Verification Checklist (all required)</p>
                {CHECKLIST_FIELDS.map(({ key, label }) => (
                  <div
                    key={key}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-navy-100 bg-navy-50/40 px-3 py-2"
                  >
                    <span className="text-navy-800">{label}</span>
                    <div className="flex items-center gap-3">
                      <label className="inline-flex items-center gap-1 cursor-pointer">
                        <input
                          type="radio"
                          name={`chk-${key}`}
                          checked={checklist[key] === true}
                          onChange={() => setChecklist((c) => ({ ...c, [key]: true }))}
                        />
                        Yes
                      </label>
                      <label className="inline-flex items-center gap-1 cursor-pointer">
                        <input
                          type="radio"
                          name={`chk-${key}`}
                          checked={checklist[key] === false}
                          onChange={() => setChecklist((c) => ({ ...c, [key]: false }))}
                        />
                        No
                      </label>
                    </div>
                  </div>
                ))}
              </div>

              <div>
                <p className="font-semibold text-navy-800 mb-1.5">Decision</p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {(
                    [
                      ['approved', 'Approved (→ Resolved)'],
                      ['needs_rework', 'Needs Rework (→ In Progress)'],
                      ['rejected', 'Rejected (→ In Progress)'],
                    ] as Array<[VerificationDecision, string]>
                  ).map(([val, text]) => (
                    <label
                      key={val}
                      className={`rounded-lg border px-3 py-2 cursor-pointer font-medium flex items-center gap-2 ${
                        decision === val
                          ? 'border-navy-900 bg-navy-50 text-navy-900'
                          : 'border-navy-200 text-navy-700'
                      }`}
                    >
                      <input
                        type="radio"
                        name="verify-decision"
                        checked={decision === val}
                        onChange={() => setDecision(val)}
                      />
                      {text}
                    </label>
                  ))}
                </div>
              </div>

              <div>
                <label htmlFor="verify-remarks" className="block font-medium text-navy-800 mb-1">
                  Verification remarks * ({remarks.length}/2000)
                </label>
                <textarea
                  id="verify-remarks"
                  rows={3}
                  maxLength={2000}
                  disabled={verifying}
                  value={remarks}
                  onChange={(e) => {
                    setRemarks(e.target.value);
                    setVerifyErr(null);
                  }}
                  placeholder="Provide factual verification remarks (min 5 characters)..."
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-xs bg-white"
                />
              </div>

              {verifyErr && <ErrorBanner title="Verification failed" message={verifyErr} />}
              {verifyOk && (
                <p className="text-xs font-medium text-civicteal-800 bg-civicteal-50 border border-civicteal-200 rounded px-3 py-2">
                  {verifyOk}
                </p>
              )}

              <div className="flex justify-end">
                <Button
                  type="submit"
                  size="sm"
                  variant="primary"
                  disabled={verifying || remarks.trim().length < 5}
                >
                  {verifying ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      Submitting Decision...
                    </>
                  ) : (
                    'Submit Verification Decision'
                  )}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* 3. Verification History */}
      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-navy-900">
            Verification History ({verifications.length})
          </h2>
        </CardHeader>
        <CardContent>
          {verLoading && <LoadingState label="Loading verification history..." />}
          {!verLoading && verError && (
            <ErrorBanner title="Could not load history" message={verError} />
          )}
          {!verLoading && !verError && verifications.length === 0 && (
            <p className="text-xs text-navy-500 text-center py-4">
              No independent verification decisions have been recorded yet.
            </p>
          )}
          {!verLoading && !verError && verifications.length > 0 && (
            <ol className="space-y-3">
              {verifications.map((rec) => {
                const meta = decisionMeta(rec.decision);
                return (
                  <li
                    key={rec.id}
                    className="rounded-lg border border-navy-100 bg-navy-50/40 p-3.5 space-y-2 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={meta.tone}>{meta.label}</Badge>
                        <span className="font-medium text-navy-800">
                          {rec.verifier_name || 'Authorized Verifier'}
                        </span>
                      </div>
                      <span className="text-navy-500">{formatDateTime(rec.verified_at)}</span>
                    </div>
                    <p className="text-navy-800">{rec.remarks}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {Object.entries(rec.checklist_json || {}).map(([k, v]) => (
                        <Badge key={k} tone={v ? 'teal' : 'slate'}>
                          {k.replace(/_/g, ' ')}: {v ? 'Yes' : 'No'}
                        </Badge>
                      ))}
                    </div>
                  </li>
                );
              })}
            </ol>
          )}
        </CardContent>
      </Card>

      {/* Ephemeral Signed-URL Modal */}
      {modalPreview && (
        <div
          className="fixed inset-0 z-50 bg-navy-950/70 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          onClick={() => setModalPreview(null)}
        >
          <div
            className="bg-white rounded-xl border border-navy-200 max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-navy-100">
              <div>
                <p className="text-sm font-semibold text-navy-900">{modalPreview.label}</p>
                {modalPreview.expiresIn && (
                  <p className="text-xs text-navy-500">
                    Temporary link expires in {Math.round(modalPreview.expiresIn / 60)} min
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={modalPreview.loading}
                  onClick={() => void modalPreview.reload()}
                >
                  <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                  Refresh Link
                </Button>
                <button
                  type="button"
                  onClick={() => setModalPreview(null)}
                  aria-label="Close preview"
                  className="p-1.5 rounded-lg text-navy-500 hover:bg-navy-50"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="p-4 flex-1 overflow-auto flex items-center justify-center bg-navy-50/40 min-h-[240px]">
              {modalPreview.loading && <LoadingState label="Generating temporary signed link..." />}
              {!modalPreview.loading && modalPreview.error && (
                <ErrorBanner title="Preview unavailable" message={modalPreview.error} />
              )}
              {!modalPreview.loading && !modalPreview.error && modalPreview.url && (
                <img
                  src={modalPreview.url}
                  alt={modalPreview.label}
                  className="max-h-[68vh] w-auto rounded-lg object-contain border border-navy-100 bg-white"
                  onError={() =>
                    setModalPreview((curr) =>
                      curr
                        ? {
                            ...curr,
                            url: null,
                            error: 'Temporary link expired or failed to load. Click Refresh Link.',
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
