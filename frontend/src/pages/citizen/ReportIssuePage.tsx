import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ImagePlus,
  Loader2,
  Trash2,
} from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Button } from '../../components/Button';
import { Badge } from '../../components/Badge';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { LocationPickerMap } from '../../components/LocationPickerMap';
import { ComplaintAnalyzerPanel } from '../../components/ComplaintAnalyzerPanel';
import { VisualAnalyzerPanel } from '../../components/VisualAnalyzerPanel';
import { useLanguage } from '../../contexts/LanguageContext';
import { getLocalizedTaxonomyName } from '../../utils/taxonomyDisplay';
import { fetchCategories, fetchRegions } from '../../services/taxonomyService';
import { createCivicIssue, uploadIssueAttachment } from '../../services/issueService';
import type { AdministrativeRegion, IssueCategory } from '../../types/taxonomy';
import {
  ASSET_CLASS_OPTIONS,
  type AssetClassHint,
  type CitizenIssueResponse,
  type IssueAttachmentResponse,
  type LocationSource,
} from '../../types/issue';

const MAX_UPLOAD_MB = 5;
const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);
const ALLOWED_EXT_REGEX = /\.(jpe?g|png|webp)$/i;

type SubmitStage = 'idle' | 'creating_issue' | 'uploading_evidence' | 'done';

export const ReportIssuePage: React.FC = () => {
  const { language, t } = useLanguage();
  const [categories, setCategories] = useState<IssueCategory[]>([]);
  const [regions, setRegions] = useState<AdministrativeRegion[]>([]);
  const [taxonomyLoading, setTaxonomyLoading] = useState(true);
  const [taxonomyError, setTaxonomyError] = useState<string | null>(null);

  // Form fields
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [regionId, setRegionId] = useState('');
  const [assetClassHint, setAssetClassHint] = useState<AssetClassHint>('unknown');
  const [safetyHazard, setSafetyHazard] = useState(false);
  const [addressText, setAddressText] = useState('');
  const [landmarkText, setLandmarkText] = useState('');
  const [latitude, setLatitude] = useState<number | null>(null);
  const [longitude, setLongitude] = useState<number | null>(null);
  const [locationSource, setLocationSource] = useState<LocationSource>('map_pin');

  // Optional evidence photo state
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);

  // Validation & submission state
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [submitStage, setSubmitStage] = useState<SubmitStage>('idle');
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [createdIssue, setCreatedIssue] = useState<CitizenIssueResponse | null>(null);
  const [uploadedAttachment, setUploadedAttachment] = useState<IssueAttachmentResponse | null>(null);
  const [attachmentWarning, setAttachmentWarning] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([fetchCategories(), fetchRegions()])
      .then(([catRes, regRes]) => {
        if (!active) return;
        setCategories(catRes.items);
        setRegions(regRes.items);
        setTaxonomyError(null);
      })
      .catch((err: unknown) => {
        if (active) {
          setTaxonomyError(
            err instanceof Error ? err.message : 'Unable to load issue categories and regions.'
          );
        }
      })
      .finally(() => {
        if (active) setTaxonomyLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Revoke object URL whenever preview changes or component unmounts
  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const handleLocationChange = (lat: number, lng: number, source: LocationSource) => {
    setLatitude(lat);
    setLongitude(lng);
    setLocationSource(source);
    setFormErrors((prev) => ({ ...prev, location: '' }));
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    const file = e.target.files?.[0];
    if (!file) return;

    if (!ALLOWED_MIME_TYPES.has(file.type) || !ALLOWED_EXT_REGEX.test(file.name)) {
      setFileError('Only JPEG (.jpg, .jpeg), PNG (.png), and WebP (.webp) images are supported.');
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    if (file.size === 0) {
      setFileError('Selected file is empty.');
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      setFileError(`File size must be ${MAX_UPLOAD_MB} MB or smaller.`);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleRemoveFile = () => {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setSelectedFile(null);
    setPreviewUrl(null);
    setFileError(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const validateForm = (): boolean => {
    const errs: Record<string, string> = {};
    if (title.trim().length < 5) {
      errs.title = 'Please enter a concise title (at least 5 characters).';
    } else if (title.trim().length > 160) {
      errs.title = 'Title must be 160 characters or fewer.';
    }
    if (description.trim().length < 15) {
      errs.description = 'Please describe the issue in at least 15 characters.';
    } else if (description.trim().length > 3000) {
      errs.description = 'Description must be 3000 characters or fewer.';
    }
    if (!categoryId) {
      errs.categoryId = 'Please select an issue category.';
    }
    if (!regionId) {
      errs.regionId = 'Please select an administrative region or ward.';
    }
    if (latitude === null || longitude === null) {
      errs.location = 'Please click the map (or enter valid coordinates) to mark the location.';
    } else if (latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180) {
      errs.location = 'Coordinates must be valid WGS-84 values.';
    }
    setFormErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    setAttachmentWarning(null);

    if (!validateForm() || latitude === null || longitude === null) {
      return;
    }

    const selectedRegion = regions.find((r) => r.id === regionId);

    // Step 1: Create the civic issue first (NEVER upload image before issue exists!)
    setSubmitStage('creating_issue');
    let issue: CitizenIssueResponse;
    try {
      issue = await createCivicIssue({
        title: title.trim(),
        description: description.trim(),
        category_id: categoryId,
        region_id: regionId,
        latitude,
        longitude,
        address_text: addressText.trim() || null,
        landmark_text: landmarkText.trim() || null,
        ward_label: selectedRegion?.region_type === 'ward' ? selectedRegion.name_en : null,
        location_source: locationSource,
        asset_class_hint: assetClassHint,
        safety_hazard_flag: safetyHazard,
      });
      setCreatedIssue(issue);
    } catch (err: unknown) {
      setSubmitStage('idle');
      setSubmitError(
        err instanceof Error ? err.message : 'Unable to submit your civic issue. Please try again.'
      );
      return;
    }

    // Step 2: Upload optional private evidence image separately
    if (selectedFile) {
      setSubmitStage('uploading_evidence');
      try {
        const attachment = await uploadIssueAttachment(issue.id, selectedFile);
        setUploadedAttachment(attachment);
      } catch (err: unknown) {
        const reason = err instanceof Error ? err.message : 'Evidence upload failed.';
        setAttachmentWarning(
          `Your civic issue was submitted successfully, but the optional evidence photo could not be attached (${reason}). You do not need to re-submit the issue.`
        );
      }
    }

    handleRemoveFile();
    setSubmitStage('done');
  };

  const handleReportAnother = () => {
    setCreatedIssue(null);
    setUploadedAttachment(null);
    setAttachmentWarning(null);
    setSubmitError(null);
    setSubmitStage('idle');
    setTitle('');
    setDescription('');
    setCategoryId('');
    setRegionId('');
    setAssetClassHint('unknown');
    setSafetyHazard(false);
    setAddressText('');
    setLandmarkText('');
    setLatitude(null);
    setLongitude(null);
    setLocationSource('map_pin');
    setFormErrors({});
    handleRemoveFile();
  };

  const isBusy = submitStage === 'creating_issue' || submitStage === 'uploading_evidence';

  // Prefer wards/zones/districts for reporting dropdown while showing real DB records grouped
  const selectableRegions = regions.filter((r) => r.region_type !== 'country');

  return (
    <DashboardLayout
      title={t('issue.reportTitle')}
      subtitle={t('issue.reportSubtitle')}
      portalLabel="Citizen Reporting"
      portalTone="navy"
    >
      <div className="mb-5">
        <Link
          to="/citizen"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-navy-700 hover:text-navy-900"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          Back to Citizen Dashboard
        </Link>
      </div>

      {taxonomyLoading && <LoadingState label="Loading categories and regions from API..." />}
      {taxonomyError && <ErrorBanner title="Could not load reporting options" message={taxonomyError} />}

      {/* Success / Partial-Success Screen */}
      {submitStage === 'done' && createdIssue && (
        <Card className="max-w-3xl">
          <CardContent className="py-8 space-y-5">
            <div className="flex items-start gap-3">
              <div className="w-11 h-11 rounded-full bg-civicteal-50 text-civicteal-700 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-6 h-6" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-navy-900">Issue Submitted Successfully</h2>
                <p className="text-sm text-navy-600 mt-1">
                  Save your tracking reference below to follow updates and verification progress.
                </p>
              </div>
            </div>

            {attachmentWarning && (
              <div
                role="alert"
                className="rounded-lg border border-saffron-200 bg-saffron-50 px-4 py-3 text-sm text-saffron-700 flex items-start gap-2.5"
              >
                <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Evidence attachment not uploaded</p>
                  <p className="mt-0.5">{attachmentWarning}</p>
                </div>
              </div>
            )}

            <div className="rounded-xl bg-navy-50 border border-navy-100 p-5 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
              <div>
                <p className="text-xs text-navy-500 font-medium">Tracking Reference Code</p>
                <p className="text-lg font-bold font-mono text-navy-900 mt-0.5">
                  {createdIssue.reference_code}
                </p>
              </div>
              <div>
                <p className="text-xs text-navy-500 font-medium">Current Status</p>
                <div className="mt-1">
                  <Badge tone="blue">{createdIssue.status}</Badge>
                </div>
              </div>
              <div>
                <p className="text-xs text-navy-500 font-medium">Assigned Department (Auto-Routed)</p>
                <p className="font-semibold text-navy-900 mt-0.5">
                  {createdIssue.department_name || 'Queued for manual district triage'}
                </p>
              </div>
              <div>
                <p className="text-xs text-navy-500 font-medium">Initial Priority</p>
                <div className="mt-1 flex items-center gap-2">
                  <Badge tone={createdIssue.priority_level === 'critical' || createdIssue.priority_level === 'high' ? 'red' : 'saffron'}>
                    {createdIssue.priority_level}
                  </Badge>
                  <span className="text-xs text-navy-600">Score {createdIssue.priority_score}/100</span>
                </div>
              </div>
              <div className="sm:col-span-2">
                <p className="text-xs text-navy-500 font-medium">Routing Explanation</p>
                <p className="text-xs text-navy-700 mt-0.5 leading-relaxed">
                  {createdIssue.routing_explanation}
                </p>
              </div>
              {uploadedAttachment && (
                <div className="sm:col-span-2 pt-3 border-t border-navy-200/70">
                  <p className="text-xs text-navy-500 font-medium">
                    Private Evidence Attached (Bucket: {uploadedAttachment.storage_bucket})
                  </p>
                  <p className="text-xs font-mono text-navy-700 mt-1 break-all">
                    SHA-256: {uploadedAttachment.sha256_hash}
                  </p>
                  <p className="text-[11px] text-navy-500 mt-1">
                    Verified {uploadedAttachment.mime_type} ({uploadedAttachment.width_px}×
                    {uploadedAttachment.height_px} px, {(uploadedAttachment.file_size_bytes / 1024).toFixed(1)} KB)
                    — stored privately, not publicly accessible.
                  </p>
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-3 pt-2">
              <Link to="/citizen">
                <Button variant="primary">Go to Citizen Dashboard</Button>
              </Link>
              <Button variant="outline" onClick={handleReportAnother}>
                Report Another Issue
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Reporting Form */}
      {!taxonomyLoading && !taxonomyError && submitStage !== 'done' && (
        <form onSubmit={handleSubmit} noValidate className="space-y-6 max-w-4xl">
          {submitError && <ErrorBanner title="Could not submit issue" message={submitError} />}

          {/* Section 1: Issue Details */}
          <Card>
            <CardHeader>
              <h2 className="text-base font-semibold text-navy-900">{t('issue.issueDetails')}</h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Provide clear facts so the routed department can understand the problem quickly.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label htmlFor="issue-title" className="block text-xs font-semibold text-navy-800 mb-1">
                  {t('issue.issueTitleLabel')} <span className="text-red-700" aria-hidden="true">*</span>
                </label>
                <input
                  id="issue-title"
                  type="text"
                  required
                  maxLength={160}
                  value={title}
                  onChange={(e) => {
                    setTitle(e.target.value);
                    setFormErrors((p) => ({ ...p, title: '' }));
                  }}
                  placeholder="e.g., Deep pothole near Gandhipuram bus stop"
                  aria-invalid={Boolean(formErrors.title)}
                  aria-describedby={formErrors.title ? 'issue-title-error' : undefined}
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                />
                {formErrors.title && (
                  <p id="issue-title-error" role="alert" className="text-xs text-red-700 mt-1">
                    {formErrors.title}
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="issue-desc" className="block text-xs font-semibold text-navy-800 mb-1">
                  {t('issue.detailedDescription')} <span className="text-red-700" aria-hidden="true">*</span>
                </label>
                <textarea
                  id="issue-desc"
                  rows={4}
                  required
                  maxLength={3000}
                  value={description}
                  onChange={(e) => {
                    setDescription(e.target.value);
                    setFormErrors((p) => ({ ...p, description: '' }));
                  }}
                  placeholder="Describe what is damaged or disrupted, how long it has been happening, and who is affected..."
                  aria-invalid={Boolean(formErrors.description)}
                  aria-describedby={formErrors.description ? 'issue-desc-error' : undefined}
                  className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                />
                <div className="flex justify-between text-[11px] mt-1">
                  <span id="issue-desc-error" role={formErrors.description ? 'alert' : undefined} className="text-red-700">
                    {formErrors.description || ''}
                  </span>
                  <span className="text-navy-500">{description.length}/3000</span>
                </div>
              </div>

              <ComplaintAnalyzerPanel
                title={title}
                description={description}
                regionId={regionId}
                latitude={latitude}
                longitude={longitude}
                landmarkText={landmarkText}
                hasPhoto={Boolean(selectedFile)}
                categories={categories}
                selectedCategoryId={categoryId}
                selectedAssetClassHint={assetClassHint}
                selectedSafetyHazardFlag={safetyHazard}
                disabled={isBusy}
                onApplyCategory={(nextCategoryId) => {
                  setCategoryId(nextCategoryId);
                  setFormErrors((p) => ({ ...p, categoryId: '' }));
                }}
                onApplyAssetClass={(nextAsset) => {
                  setAssetClassHint(nextAsset);
                }}
                onApplySafetyHazard={(nextFlag) => {
                  setSafetyHazard(nextFlag);
                }}
                onAcceptAll={({ categoryId: nextCategoryId, assetClassHint: nextAsset, safetyHazardFlag: nextFlag }) => {
                  if (nextCategoryId) {
                    setCategoryId(nextCategoryId);
                    setFormErrors((p) => ({ ...p, categoryId: '' }));
                  }
                  setAssetClassHint(nextAsset);
                  setSafetyHazard(nextFlag);
                }}
              />

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="issue-category" className="block text-xs font-semibold text-navy-800 mb-1">
                    {t('issue.category')} <span className="text-red-700" aria-hidden="true">*</span>
                  </label>
                  <select
                    id="issue-category"
                    required
                    value={categoryId}
                    onChange={(e) => {
                      setCategoryId(e.target.value);
                      setFormErrors((p) => ({ ...p, categoryId: '' }));
                    }}
                    aria-invalid={Boolean(formErrors.categoryId)}
                    aria-describedby={formErrors.categoryId ? 'issue-category-error' : undefined}
                    className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                  >
                    <option value="">{t('issue.selectCategory')}</option>
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {getLocalizedTaxonomyName(cat, language)}
                      </option>
                    ))}
                  </select>
                  {formErrors.categoryId && (
                    <p id="issue-category-error" role="alert" className="text-xs text-red-700 mt-1">
                      {formErrors.categoryId}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="issue-region" className="block text-xs font-semibold text-navy-800 mb-1">
                    {t('issue.regionWard')} <span className="text-red-700" aria-hidden="true">*</span>
                  </label>
                  <select
                    id="issue-region"
                    required
                    value={regionId}
                    onChange={(e) => {
                      setRegionId(e.target.value);
                      setFormErrors((p) => ({ ...p, regionId: '' }));
                    }}
                    aria-invalid={Boolean(formErrors.regionId)}
                    aria-describedby={formErrors.regionId ? 'issue-region-error' : undefined}
                    className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                  >
                    <option value="">{t('issue.selectRegion')}</option>
                    {selectableRegions.map((reg) => (
                      <option key={reg.id} value={reg.id}>
                        {getLocalizedTaxonomyName(reg, language)} ({reg.region_type})
                      </option>
                    ))}
                  </select>
                  {formErrors.regionId && (
                    <p id="issue-region-error" role="alert" className="text-xs text-red-700 mt-1">
                      {formErrors.regionId}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label htmlFor="asset-class-hint" className="block text-xs font-semibold text-navy-800 mb-1">
                  {t('issue.assetClassHint')}
                </label>
                <select
                  id="asset-class-hint"
                  value={assetClassHint}
                  onChange={(e) => setAssetClassHint(e.target.value as AssetClassHint)}
                  className="w-full rounded-lg border border-navy-200 bg-white px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                >
                  {ASSET_CLASS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label} — {opt.hint}
                    </option>
                  ))}
                </select>
              </div>

              <label className="flex items-start gap-2.5 rounded-lg border border-saffron-200 bg-saffron-50/60 px-3.5 py-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={safetyHazard}
                  onChange={(e) => setSafetyHazard(e.target.checked)}
                  className="mt-0.5 rounded border-navy-300 text-saffron-600 focus:ring-saffron-500"
                />
                <span className="text-xs text-navy-800 leading-relaxed">
                  <strong>{t('issue.safetyHazardLabel')}</strong> (e.g., risk of falls, exposed wiring, open
                  drain, blocked junction). Non-emergency only — for life-threatening emergencies,
                  contact official emergency services immediately.
                </span>
              </label>
            </CardContent>
          </Card>

          {/* Section 2: Location & Interactive Map */}
          <Card>
            <CardHeader>
              <h2 className="text-base font-semibold text-navy-900">2. Location Selection</h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Public transparency maps automatically round exact coordinates (~110 m grid) to
                protect your privacy.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              <LocationPickerMap
                latitude={latitude}
                longitude={longitude}
                onChange={handleLocationChange}
              />
              {formErrors.location && (
                <p role="alert" className="text-xs font-medium text-red-700">
                  {formErrors.location}
                </p>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                <div>
                  <label htmlFor="address-text" className="block text-xs font-semibold text-navy-800 mb-1">
                    Street / Address (Optional, Private)
                  </label>
                  <input
                    id="address-text"
                    type="text"
                    maxLength={255}
                    value={addressText}
                    onChange={(e) => setAddressText(e.target.value)}
                    placeholder="House/shop number or street stretch"
                    className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                  />
                </div>
                <div>
                  <label htmlFor="landmark-text" className="block text-xs font-semibold text-navy-800 mb-1">
                    Nearby Landmark (Optional)
                  </label>
                  <input
                    id="landmark-text"
                    type="text"
                    maxLength={160}
                    value={landmarkText}
                    onChange={(e) => setLandmarkText(e.target.value)}
                    placeholder="e.g., Near bus stand, school, or junction"
                    className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                  />
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Section 3: Optional Evidence Photo */}
          <Card>
            <CardHeader>
              <h2 className="text-base font-semibold text-navy-900">
                3. Evidence Photo (Optional)
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                JPEG, PNG, or WebP up to {MAX_UPLOAD_MB} MB. Stored securely in a private bucket
                with a SHA-256 fingerprint — never exposed via permanent public URLs.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <input
                  ref={fileInputRef}
                  id="evidence-photo"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleFileSelect}
                  className="hidden"
                />
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isBusy}
                >
                  <ImagePlus className="w-4 h-4" aria-hidden="true" />
                  {selectedFile ? 'Replace Photo' : 'Choose Evidence Photo'}
                </Button>
                {selectedFile && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleRemoveFile}
                    disabled={isBusy}
                    className="text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                    Remove
                  </Button>
                )}
              </div>

              {fileError && (
                <p role="alert" className="text-xs font-medium text-red-700">
                  {fileError}
                </p>
              )}

              {selectedFile && previewUrl && (
                <>
                  <div className="flex flex-col sm:flex-row items-start gap-4 rounded-lg border border-navy-100 bg-navy-50/40 p-3">
                    <img
                      src={previewUrl}
                      alt="Local preview of selected civic issue evidence"
                      className="w-36 h-28 object-cover rounded-lg border border-navy-200 bg-white shrink-0"
                    />
                    <div className="text-xs text-navy-700 space-y-1">
                      <p className="font-semibold text-navy-900 break-all">{selectedFile.name}</p>
                      <p>Type: {selectedFile.type}</p>
                      <p>Size: {(selectedFile.size / 1024).toFixed(1)} KB</p>
                      <p className="text-[11px] text-navy-500 pt-1">
                        Note: The backend independently verifies the actual image bytes after the
                        issue is created.
                      </p>
                    </div>
                  </div>

                  <VisualAnalyzerPanel
                    file={selectedFile}
                    categories={categories}
                    selectedCategoryId={categoryId}
                    selectedAssetClassHint={assetClassHint}
                    selectedSafetyHazardFlag={safetyHazard}
                    disabled={isBusy}
                    onApplyCategory={(nextCategoryId) => {
                      setCategoryId(nextCategoryId);
                      setFormErrors((p) => ({ ...p, categoryId: '' }));
                    }}
                    onApplyAssetClass={(nextAsset) => {
                      setAssetClassHint(nextAsset);
                    }}
                    onApplySafetyHazard={(nextFlag) => {
                      setSafetyHazard(nextFlag);
                    }}
                    onAcceptAll={({
                      categoryId: nextCategoryId,
                      assetClassHint: nextAsset,
                      safetyHazardFlag: nextFlag,
                    }) => {
                      if (nextCategoryId) {
                        setCategoryId(nextCategoryId);
                        setFormErrors((p) => ({ ...p, categoryId: '' }));
                      }
                      if (nextAsset) {
                        setAssetClassHint(nextAsset);
                      }
                      if (typeof nextFlag === 'boolean') {
                        setSafetyHazard(nextFlag);
                      }
                    }}
                  />
                </>
              )}
            </CardContent>
          </Card>

          {/* Submit Bar */}
          <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
            <p className="text-xs text-navy-500">
              Submitting records a simulated Coimbatore pilot issue linked to your account.
            </p>
            <Button type="submit" variant="accent" size="lg" disabled={isBusy}>
              {submitStage === 'creating_issue' && (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                  {t('issue.submitting')}
                </>
              )}
              {submitStage === 'uploading_evidence' && (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                  Uploading Private Evidence...
                </>
              )}
              {submitStage === 'idle' && t('issue.submitReport')}
            </Button>
          </div>
        </form>
      )}
    </DashboardLayout>
  );
};
