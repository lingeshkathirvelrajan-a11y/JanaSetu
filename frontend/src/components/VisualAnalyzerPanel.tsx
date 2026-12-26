import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Camera,
  Check,
  CheckCircle2,
  CopyCheck,
  Eye,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { useLanguage } from '../contexts/LanguageContext';
import {
  analyzeCivicPhoto,
  formatVisualAnalyzerError,
  MAX_VISUAL_CONTEXT_NOTE_CHARS,
  type VisualAnalyzerFriendlyError,
} from '../services/visualAnalyzerService';
import type { AssetClassHint } from '../types/issue';
import type { IssueCategory } from '../types/taxonomy';
import type { ImageQualityStatus, VisualAnalysisResponse } from '../types/visualAnalyzer';
import { getAssetClassLabel } from '../utils/issueDisplay';
import { getLocalizedTaxonomyName } from '../utils/taxonomyDisplay';

interface VisualAnalyzerPanelProps {
  file: File;
  categories: IssueCategory[];
  selectedCategoryId: string;
  selectedAssetClassHint: AssetClassHint;
  selectedSafetyHazardFlag: boolean;
  disabled?: boolean;
  onApplyCategory: (categoryId: string) => void;
  onApplyAssetClass: (assetClassHint: AssetClassHint) => void;
  onApplySafetyHazard: (flag: boolean) => void;
  onAcceptAll: (updates: {
    categoryId?: string;
    assetClassHint?: AssetClassHint;
    safetyHazardFlag?: boolean;
  }) => void;
}

const QUALITY_BADGE_TONE: Record<ImageQualityStatus, 'teal' | 'saffron' | 'red' | 'slate'> = {
  good: 'teal',
  caution: 'saffron',
  poor: 'red',
  unavailable: 'slate',
};

export const VisualAnalyzerPanel: React.FC<VisualAnalyzerPanelProps> = ({
  file,
  categories,
  selectedCategoryId,
  selectedAssetClassHint,
  selectedSafetyHazardFlag,
  disabled = false,
  onApplyCategory,
  onApplyAssetClass,
  onApplySafetyHazard,
  onAcceptAll,
}) => {
  const { language, t } = useLanguage();

  const [contextNote, setContextNote] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<VisualAnalysisResponse | null>(null);
  const [error, setError] = useState<VisualAnalyzerFriendlyError | null>(null);
  const [applyNotice, setApplyNotice] = useState<string | null>(null);

  // Guard against stale async responses after file replacement/removal or unmount.
  const requestIdRef = useRef(0);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    requestIdRef.current += 1;
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setAnalyzing(false);
    setAnalysis(null);
    setError(null);
    setApplyNotice(null);

    return () => {
      requestIdRef.current += 1;
      abortControllerRef.current?.abort();
      abortControllerRef.current = null;
    };
  }, [file]);

  const matchedActiveCategory = useMemo(() => {
    if (!analysis?.recommended_category) return null;
    const targetCode = analysis.recommended_category.category_code;
    return categories.find((cat) => cat.code === targetCode) ?? null;
  }, [analysis, categories]);

  const handleAnalyze = async () => {
    if (analyzing || disabled) return;

    const currentRequestId = requestIdRef.current + 1;
    requestIdRef.current = currentRequestId;

    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;

    setError(null);
    setApplyNotice(null);
    setAnalyzing(true);

    try {
      const result = await analyzeCivicPhoto(
        {
          file,
          language,
          contextNote: contextNote.trim() || null,
        },
        controller.signal
      );

      if (requestIdRef.current !== currentRequestId) return;
      setAnalysis(result);
    } catch (err: unknown) {
      if (requestIdRef.current !== currentRequestId) return;
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(formatVisualAnalyzerError(err, language));
    } finally {
      if (requestIdRef.current === currentRequestId) {
        setAnalyzing(false);
        abortControllerRef.current = null;
      }
    }
  };

  const handleDismiss = () => {
    requestIdRef.current += 1;
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setAnalyzing(false);
    setAnalysis(null);
    setError(null);
    setApplyNotice(null);
  };

  const handleApplyCategoryClick = () => {
    if (!matchedActiveCategory) return;
    onApplyCategory(matchedActiveCategory.id);
    setApplyNotice(t('visual.appliedFieldNotice'));
  };

  const handleApplyAssetClick = () => {
    if (!analysis?.recommended_asset_class) return;
    onApplyAssetClass(analysis.recommended_asset_class.asset_class_hint);
    setApplyNotice(t('visual.appliedFieldNotice'));
  };

  const handleApplySafetyClick = () => {
    if (!analysis) return;
    onApplySafetyHazard(analysis.suggested_safety_hazard_flag);
    setApplyNotice(t('visual.appliedFieldNotice'));
  };

  const handleAcceptAllClick = () => {
    if (!analysis) return;
    onAcceptAll({
      categoryId: matchedActiveCategory?.id,
      assetClassHint: analysis.recommended_asset_class?.asset_class_hint,
      safetyHazardFlag: analysis.is_civic_issue_detected
        ? analysis.suggested_safety_hazard_flag
        : undefined,
    });
    setApplyNotice(t('visual.appliedAllNotice'));
  };

  const isCategoryApplied =
    Boolean(matchedActiveCategory) && selectedCategoryId === matchedActiveCategory?.id;
  const isAssetApplied =
    Boolean(analysis?.recommended_asset_class) &&
    selectedAssetClassHint === analysis?.recommended_asset_class?.asset_class_hint;
  const isSafetyApplied =
    Boolean(analysis?.is_civic_issue_detected) &&
    selectedSafetyHazardFlag === analysis?.suggested_safety_hazard_flag;

  const hasAnyApplicableSuggestion = Boolean(
    matchedActiveCategory ||
      analysis?.recommended_asset_class ||
      analysis?.is_civic_issue_detected
  );

  const qualityStatusLabel = (status: ImageQualityStatus): string => {
    if (status === 'good') return t('visual.qualityGood');
    if (status === 'caution') return t('visual.qualityCaution');
    if (status === 'poor') return t('visual.qualityPoor');
    return t('visual.qualityUnavailable');
  };

  const blurLabel = (value: string): string => {
    if (value === 'clear') return t('visual.blurClear');
    if (value === 'possibly_blurry') return t('visual.blurPossiblyBlurry');
    return t('visual.unavailableValue');
  };

  const brightnessLabel = (value: string): string => {
    if (value === 'balanced') return t('visual.brightnessBalanced');
    if (value === 'possibly_underexposed') return t('visual.brightnessUnderexposed');
    if (value === 'possibly_overexposed') return t('visual.brightnessOverexposed');
    return t('visual.unavailableValue');
  };

  return (
    <section
      aria-label={t('visual.title')}
      className="rounded-xl border border-civicteal-200 bg-civicteal-50/30 p-4 space-y-4 overflow-x-hidden"
    >
      {/* Header & Analyze Trigger */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="space-y-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-bold text-navy-900 inline-flex items-center gap-1.5">
              <Camera className="w-4 h-4 text-civicteal-700 shrink-0" aria-hidden="true" />
              {t('visual.title')}
            </h3>
            <Badge tone="slate">{t('visual.advisoryBadge')}</Badge>
            <Badge tone="navy">{t('visual.readOnlyBadge')}</Badge>
          </div>
          <p className="text-xs text-navy-600 leading-relaxed">{t('visual.subtitle')}</p>
          <p className="text-[11px] text-navy-500 inline-flex items-start gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-civicteal-700 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{t('visual.privacyNotice')}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={disabled || analyzing}
            onClick={() => void handleAnalyze()}
          >
            {analyzing ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                {t('visual.analyzingButton')}
              </>
            ) : analysis ? (
              <>
                <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                {t('visual.reanalyzeButton')}
              </>
            ) : (
              <>
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                {t('visual.analyzeButton')}
              </>
            )}
          </Button>
          {(analysis || error) && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={analyzing}
              onClick={handleDismiss}
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
              {t('visual.dismissButton')}
            </Button>
          )}
        </div>
      </div>

      {/* Optional Non-PII Context Note */}
      <div className="space-y-1">
        <label
          htmlFor="visual-context-note"
          className="block text-[11px] font-semibold text-navy-700"
        >
          {t('visual.contextNoteLabel')}
        </label>
        <input
          id="visual-context-note"
          type="text"
          maxLength={MAX_VISUAL_CONTEXT_NOTE_CHARS}
          disabled={disabled || analyzing}
          value={contextNote}
          onChange={(e) => setContextNote(e.target.value)}
          placeholder={t('visual.contextNotePlaceholder')}
          className="w-full rounded-lg border border-navy-200 bg-white px-3 py-1.5 text-xs text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1 disabled:opacity-60"
        />
      </div>

      {/* API Error Banner */}
      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-xs text-red-900 flex flex-wrap items-start justify-between gap-2"
        >
          <div className="flex items-start gap-2 min-w-0 flex-1">
            <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-semibold">{t('visual.errorTitle')}</p>
              <p className="mt-0.5 leading-relaxed [overflow-wrap:anywhere]">{error.message}</p>
            </div>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={disabled || analyzing}
            onClick={() => void handleAnalyze()}
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            {t('visual.retryButton')}
          </Button>
        </div>
      )}

      {/* Explicit Apply Confirmation Notice */}
      {applyNotice && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-lg border border-civicteal-200 bg-white px-3 py-2 text-xs text-civicteal-800 flex items-start gap-2"
        >
          <CheckCircle2 className="w-4 h-4 text-civicteal-700 shrink-0 mt-0.5" aria-hidden="true" />
          <span className="leading-relaxed">{applyNotice}</span>
        </div>
      )}

      {/* Structured Visual Analysis Output */}
      {analysis && (
        <div className="space-y-3 pt-1">
          {/* Source Status Bar & Accept All */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy-100 bg-white px-3 py-2.5">
            <div className="flex flex-wrap items-center gap-1.5 min-w-0">
              {analysis.source_mode === 'llm' ? (
                <Badge tone="teal">
                  <Sparkles className="w-3 h-3" aria-hidden="true" />
                  {t('visual.modeLlmBadge')}
                </Badge>
              ) : (
                <Badge tone="saffron">
                  <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                  {t('visual.modeFallbackBadge')}
                </Badge>
              )}
              <Badge tone={analysis.is_civic_issue_detected ? 'blue' : 'slate'}>
                {analysis.is_civic_issue_detected
                  ? t('visual.issueDetectedBadge')
                  : t('visual.noIssueDetectedBadge')}
              </Badge>
              <span className="text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                {analysis.source_mode === 'llm'
                  ? t('visual.sourceLlmDetail', { model: analysis.model || 'Gemini' })
                  : t('visual.sourceFallbackDetail', {
                      reason: analysis.fallback_reason || 'AI_UNAVAILABLE',
                    })}
              </span>
            </div>

            {hasAnyApplicableSuggestion && (
              <Button
                type="button"
                variant="primary"
                size="sm"
                disabled={disabled || analyzing}
                onClick={handleAcceptAllClick}
              >
                <CopyCheck className="w-3.5 h-3.5" aria-hidden="true" />
                {t('visual.acceptAllButton')}
              </Button>
            )}
          </div>

          {/* Manual Review Recommendation Banner */}
          {analysis.manual_review_recommended && (
            <div
              role="status"
              className="rounded-lg border border-saffron-200 bg-saffron-50 px-3.5 py-2.5 text-xs text-saffron-900 flex items-start gap-2"
            >
              <AlertTriangle className="w-4 h-4 text-saffron-700 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="min-w-0 space-y-0.5">
                <p className="font-semibold">{t('visual.manualReviewTitle')}</p>
                <p className="leading-relaxed [overflow-wrap:anywhere]">
                  {analysis.manual_review_reason || t('visual.manualReviewDefault')}
                </p>
              </div>
            </div>
          )}

          {/* Visible Scene Summary & Observations */}
          <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500 inline-flex items-center gap-1.5">
                <Eye className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                {t('visual.summaryTitle')}
              </h4>
              {analysis.confidence !== null && (
                <Badge tone="navy">
                  {t('visual.confidenceLabel', {
                    pct: Math.round(analysis.confidence * 100),
                  })}
                </Badge>
              )}
            </div>
            {analysis.detected_issue_label && (
              <p className="text-sm font-semibold text-navy-900 [overflow-wrap:anywhere]">
                {analysis.detected_issue_label}
              </p>
            )}
            <p className="text-xs text-navy-800 leading-relaxed [overflow-wrap:anywhere]">
              {analysis.visual_summary}
            </p>
            {analysis.confidence !== null && (
              <p className="text-[10px] text-navy-500">{t('visual.confidenceAdvisoryNote')}</p>
            )}

            {analysis.visual_observations.length > 0 && (
              <div className="pt-2 border-t border-navy-100 space-y-1">
                <h5 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                  {t('visual.observationsTitle')}
                </h5>
                <ul className="list-disc pl-4 space-y-0.5 text-xs text-navy-700">
                  {analysis.visual_observations.map((obs, idx) => (
                    <li key={idx} className="[overflow-wrap:anywhere]">
                      {obs}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Recommendations & Quality Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {/* Suggested Category */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 flex flex-col justify-between gap-2.5">
              <div className="space-y-1">
                <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                  {t('visual.categoryTitle')}
                </h4>
                {analysis.recommended_category ? (
                  <>
                    <p className="text-sm font-semibold text-navy-900 [overflow-wrap:anywhere]">
                      {matchedActiveCategory
                        ? getLocalizedTaxonomyName(matchedActiveCategory, language)
                        : language === 'ta' && analysis.recommended_category.category_name_ta
                          ? analysis.recommended_category.category_name_ta
                          : analysis.recommended_category.category_name}
                    </p>
                    <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                      {analysis.recommended_category.reason}
                    </p>
                    {!matchedActiveCategory && (
                      <p className="text-[11px] text-saffron-700 font-medium">
                        {t('visual.categoryUnavailableWarning')}
                      </p>
                    )}
                  </>
                ) : (
                  <p className="text-xs text-navy-500">{t('visual.noRecommendation')}</p>
                )}
              </div>
              {analysis.recommended_category && (
                <div>
                  <Button
                    type="button"
                    variant={isCategoryApplied ? 'outline' : 'secondary'}
                    size="sm"
                    disabled={!matchedActiveCategory || disabled || analyzing}
                    onClick={handleApplyCategoryClick}
                  >
                    {isCategoryApplied ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                        {t('visual.appliedCategory')}
                      </>
                    ) : (
                      t('visual.applyCategory')
                    )}
                  </Button>
                </div>
              )}
            </div>

            {/* Suggested Asset / Routing Hint */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 flex flex-col justify-between gap-2.5">
              <div className="space-y-1">
                <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                  {t('visual.assetClassTitle')}
                </h4>
                {analysis.recommended_asset_class ? (
                  <>
                    <p className="text-sm font-semibold text-navy-900 [overflow-wrap:anywhere]">
                      {getAssetClassLabel(analysis.recommended_asset_class.asset_class_hint)}
                    </p>
                    <p className="text-[11px] text-navy-500">
                      {t('visual.assetRoutingHintNote')}
                    </p>
                    <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                      {analysis.recommended_asset_class.reason}
                    </p>
                  </>
                ) : (
                  <p className="text-xs text-navy-500">{t('visual.noRecommendation')}</p>
                )}
              </div>
              {analysis.recommended_asset_class && (
                <div>
                  <Button
                    type="button"
                    variant={isAssetApplied ? 'outline' : 'secondary'}
                    size="sm"
                    disabled={disabled || analyzing}
                    onClick={handleApplyAssetClick}
                  >
                    {isAssetApplied ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                        {t('visual.appliedAssetClass')}
                      </>
                    ) : (
                      t('visual.applyAssetClass')
                    )}
                  </Button>
                </div>
              )}
            </div>

            {/* Visible Severity & Safety Flag */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 flex flex-col justify-between gap-2.5">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                    {t('visual.severityTitle')}
                  </h4>
                  <Badge tone={analysis.suggested_safety_hazard_flag ? 'red' : 'slate'}>
                    <ShieldAlert className="w-3 h-3" aria-hidden="true" />
                    {analysis.suggested_safety_hazard_flag
                      ? t('visual.safetyHazardSuggested')
                      : t('visual.safetyHazardNotSuggested')}
                  </Badge>
                </div>
                <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                  {analysis.severity_observations}
                </p>
              </div>
              {analysis.is_civic_issue_detected && (
                <div>
                  <Button
                    type="button"
                    variant={isSafetyApplied ? 'outline' : 'secondary'}
                    size="sm"
                    disabled={disabled || analyzing}
                    onClick={handleApplySafetyClick}
                  >
                    {isSafetyApplied ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                        {t('visual.appliedSafetyFlag')}
                      </>
                    ) : (
                      t('visual.applySafetyFlag')
                    )}
                  </Button>
                </div>
              )}
            </div>

            {/* Deterministic Image Quality Card */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-1.5">
                <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                  {t('visual.qualityTitle')}
                </h4>
                <Badge tone={QUALITY_BADGE_TONE[analysis.image_quality.status]}>
                  {qualityStatusLabel(analysis.image_quality.status)}
                </Badge>
              </div>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs">
                <div>
                  <dt className="text-[10px] text-navy-500">{t('visual.blurLabel')}</dt>
                  <dd className="font-medium text-navy-900">
                    {blurLabel(analysis.image_quality.blur_advisory)}
                  </dd>
                </div>
                <div>
                  <dt className="text-[10px] text-navy-500">{t('visual.brightnessLabel')}</dt>
                  <dd className="font-medium text-navy-900">
                    {brightnessLabel(analysis.image_quality.brightness_advisory)}
                  </dd>
                </div>
              </dl>
              <p className="text-[11px] text-navy-500">
                {t('visual.dimensionsLabel', {
                  width: analysis.image_quality.width_px,
                  height: analysis.image_quality.height_px,
                })}
              </p>
              {analysis.image_quality.blank_image_suspected && (
                <p className="text-[11px] font-medium text-red-700">
                  {t('visual.blankImageWarning')}
                </p>
              )}
              {analysis.image_quality.low_contrast_detected &&
                !analysis.image_quality.blank_image_suspected && (
                  <p className="text-[11px] font-medium text-saffron-700">
                    {t('visual.lowContrastWarning')}
                  </p>
                )}
              {analysis.image_quality.warnings.length > 0 && (
                <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-saffron-800">
                  {analysis.image_quality.warnings.map((w, idx) => (
                    <li key={idx} className="[overflow-wrap:anywhere]">
                      {w}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Missing Visual Information */}
          {analysis.missing_information.length > 0 && (
            <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-1.5">
              <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                {t('visual.missingInfoTitle')}
              </h4>
              <ul className="list-disc pl-4 space-y-0.5 text-xs text-navy-700">
                {analysis.missing_information.map((item, idx) => (
                  <li key={idx} className="[overflow-wrap:anywhere]">
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Source & Advisory Disclaimer */}
          <div className="rounded-lg border border-navy-100 bg-navy-50/50 px-3 py-2 text-[11px] text-navy-600 space-y-0.5">
            <p className="font-semibold text-navy-700">{t('visual.sourceTitle')}</p>
            <p className="leading-relaxed [overflow-wrap:anywhere]">{analysis.disclaimer}</p>
          </div>
        </div>
      )}
    </section>
  );
};
