import React, { useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Building2,
  Check,
  CheckCircle2,
  CopyCheck,
  Info,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { useLanguage } from '../contexts/LanguageContext';
import {
  analyzeComplaint,
  formatAnalyzerError,
  type AnalyzerFriendlyError,
} from '../services/complaintAnalyzerService';
import type { ComplaintAnalysisResponse } from '../types/complaintAnalyzer';
import type { AssetClassHint } from '../types/issue';
import type { IssueCategory } from '../types/taxonomy';
import { getAssetClassLabel, getPriorityDisplay, getStatusDisplay } from '../utils/issueDisplay';
import { getLocalizedTaxonomyName } from '../utils/taxonomyDisplay';

const MIN_DESCRIPTION_LENGTH = 15;

interface ComplaintAnalyzerPanelProps {
  title: string;
  description: string;
  regionId: string;
  latitude: number | null;
  longitude: number | null;
  landmarkText: string;
  hasPhoto: boolean;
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
    assetClassHint: AssetClassHint;
    safetyHazardFlag: boolean;
  }) => void;
}

export const ComplaintAnalyzerPanel: React.FC<ComplaintAnalyzerPanelProps> = ({
  title,
  description,
  regionId,
  latitude,
  longitude,
  landmarkText,
  hasPhoto,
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

  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<ComplaintAnalysisResponse | null>(null);
  const [error, setError] = useState<AnalyzerFriendlyError | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [applyNotice, setApplyNotice] = useState<string | null>(null);

  const trimmedDescLen = description.trim().length;
  const canAnalyze = !disabled && !analyzing && trimmedDescLen >= MIN_DESCRIPTION_LENGTH;

  // Map the backend's canonical `category_code` strictly to an active DB category record from props.
  const matchedActiveCategory = useMemo(() => {
    if (!analysis) return null;
    return (
      categories.find((cat) => cat.code === analysis.recommended_category.category_code) ?? null
    );
  }, [analysis, categories]);

  const handleAnalyze = async () => {
    if (analyzing || disabled) return;
    setError(null);
    setApplyNotice(null);

    if (trimmedDescLen < MIN_DESCRIPTION_LENGTH) {
      setValidationError(t('analyzer.minDescriptionError'));
      return;
    }

    setValidationError(null);
    setAnalyzing(true);
    try {
      const result = await analyzeComplaint({
        title: title.trim() || null,
        description: description.trim(),
        language,
        region_id: regionId || null,
        latitude,
        longitude,
        landmark_text: landmarkText.trim() || null,
        has_photo: hasPhoto,
        selected_category_id: selectedCategoryId || null,
        selected_asset_class_hint: selectedAssetClassHint,
        selected_safety_hazard_flag: selectedSafetyHazardFlag,
      });
      setAnalysis(result);
    } catch (err: unknown) {
      setError(formatAnalyzerError(err, language));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDismiss = () => {
    setAnalysis(null);
    setError(null);
    setValidationError(null);
    setApplyNotice(null);
  };

  const handleApplyCategoryClick = () => {
    if (!matchedActiveCategory) return;
    onApplyCategory(matchedActiveCategory.id);
    setApplyNotice(t('analyzer.appliedFieldNotice'));
  };

  const handleApplyAssetClick = () => {
    if (!analysis) return;
    onApplyAssetClass(analysis.recommended_asset_class.asset_class_hint);
    setApplyNotice(t('analyzer.appliedFieldNotice'));
  };

  const handleApplySafetyClick = () => {
    if (!analysis) return;
    onApplySafetyHazard(analysis.severity_assessment.suggested_safety_hazard_flag);
    setApplyNotice(t('analyzer.appliedFieldNotice'));
  };

  const handleAcceptAllClick = () => {
    if (!analysis) return;
    onAcceptAll({
      categoryId: matchedActiveCategory?.id,
      assetClassHint: analysis.recommended_asset_class.asset_class_hint,
      safetyHazardFlag: analysis.severity_assessment.suggested_safety_hazard_flag,
    });
    setApplyNotice(t('analyzer.appliedAllNotice'));
  };

  const isCategoryApplied =
    Boolean(matchedActiveCategory) && selectedCategoryId === matchedActiveCategory?.id;
  const isAssetApplied =
    Boolean(analysis) &&
    selectedAssetClassHint === analysis?.recommended_asset_class.asset_class_hint;
  const isSafetyApplied =
    Boolean(analysis) &&
    selectedSafetyHazardFlag === analysis?.severity_assessment.suggested_safety_hazard_flag;

  const priorityMeta = analysis
    ? getPriorityDisplay(analysis.priority_recommendation.priority_level)
    : null;

  return (
    <section
      aria-label={t('analyzer.title')}
      className="rounded-xl border border-civicteal-200 bg-civicteal-50/35 p-4 space-y-4 overflow-x-hidden"
    >
      {/* Header & Analyze Action */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="space-y-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-bold text-navy-900 inline-flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-civicteal-700 shrink-0" aria-hidden="true" />
              {t('analyzer.title')}
            </h3>
            <Badge tone="slate">{t('analyzer.advisoryBadge')}</Badge>
            <Badge tone="navy">{t('analyzer.readOnlyBadge')}</Badge>
          </div>
          <p className="text-xs text-navy-600 leading-relaxed">{t('analyzer.subtitle')}</p>
          <p className="text-[11px] text-navy-500">{t('analyzer.advisoryNotice')}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={!canAnalyze}
            onClick={() => void handleAnalyze()}
          >
            {analyzing ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                {t('analyzer.analyzingButton')}
              </>
            ) : analysis ? (
              <>
                <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                {t('analyzer.reanalyzeButton')}
              </>
            ) : (
              <>
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                {t('analyzer.analyzeButton')}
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
              {t('analyzer.dismissButton')}
            </Button>
          )}
        </div>
      </div>

      {/* Helper hint / Validation feedback */}
      {!analysis && !error && !validationError && trimmedDescLen < MIN_DESCRIPTION_LENGTH && (
        <p className="text-[11px] text-navy-500 inline-flex items-center gap-1.5">
          <Info className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
          {t('analyzer.minDescriptionHint')}
        </p>
      )}
      {validationError && (
        <p role="alert" className="text-xs font-medium text-red-700 flex items-center gap-1.5">
          <AlertCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
          {validationError}
        </p>
      )}

      {/* API Error Banner */}
      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-xs text-red-900 flex flex-wrap items-start justify-between gap-2"
        >
          <div className="flex items-start gap-2 min-w-0 flex-1">
            <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="min-w-0">
              <p className="font-semibold">{t('analyzer.errorTitle')}</p>
              <p className="mt-0.5 leading-relaxed [overflow-wrap:anywhere]">{error.message}</p>
            </div>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={!canAnalyze}
            onClick={() => void handleAnalyze()}
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            {t('analyzer.retryButton')}
          </Button>
        </div>
      )}

      {/* Confirmation Notice */}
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

      {/* Structured Analysis Output */}
      {analysis && (
        <div className="space-y-3 pt-1">
          {/* Source / Fallback Status Bar + Accept All */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy-100 bg-white px-3 py-2.5">
            <div className="flex flex-wrap items-center gap-1.5 min-w-0">
              {analysis.source_mode === 'llm' ? (
                <Badge tone="teal">
                  <Sparkles className="w-3 h-3" aria-hidden="true" />
                  {t('analyzer.modeLlmBadge')}
                </Badge>
              ) : (
                <Badge tone="saffron">
                  <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                  {t('analyzer.modeFallbackBadge')}
                </Badge>
              )}
              <span className="text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                {analysis.source_mode === 'llm'
                  ? t('analyzer.sourceLlmDetail', { model: analysis.model || 'Gemini' })
                  : t('analyzer.sourceFallbackDetail', {
                      reason: analysis.fallback_reason || 'AI_UNAVAILABLE',
                    })}
              </span>
            </div>

            <Button
              type="button"
              variant="primary"
              size="sm"
              disabled={disabled || analyzing}
              onClick={handleAcceptAllClick}
            >
              <CopyCheck className="w-3.5 h-3.5" aria-hidden="true" />
              {t('analyzer.acceptAllButton')}
            </Button>
          </div>

          {/* 1. Complaint Summary */}
          <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-1">
            <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
              {t('analyzer.summaryTitle')}
            </h4>
            <p className="text-xs text-navy-900 leading-relaxed [overflow-wrap:anywhere]">
              {analysis.summary}
            </p>
          </div>

          {/* 2–5. Category, Asset Class, Severity, Priority Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {/* 2. Recommended Category */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 flex flex-col justify-between gap-2.5">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                    {t('analyzer.categoryTitle')}
                  </h4>
                  <Badge tone="navy">
                    {t('analyzer.confidenceLabel', {
                      pct: Math.round(analysis.recommended_category.confidence * 100),
                    })}
                  </Badge>
                </div>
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
                    {t('analyzer.categoryUnavailableWarning')}
                  </p>
                )}
              </div>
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
                      {t('analyzer.appliedCategory')}
                    </>
                  ) : (
                    t('analyzer.applyCategory')
                  )}
                </Button>
              </div>
            </div>

            {/* 3. Recommended Asset Class */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 flex flex-col justify-between gap-2.5">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                    {t('analyzer.assetClassTitle')}
                  </h4>
                  <Badge tone="slate">
                    {t('analyzer.confidenceLabel', {
                      pct: Math.round(analysis.recommended_asset_class.confidence * 100),
                    })}
                  </Badge>
                </div>
                <p className="text-sm font-semibold text-navy-900 [overflow-wrap:anywhere]">
                  {getAssetClassLabel(analysis.recommended_asset_class.asset_class_hint)}
                </p>
                <p className="text-[11px] text-navy-500">{t('analyzer.assetRoutingHintNote')}</p>
                <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                  {analysis.recommended_asset_class.reason}
                </p>
              </div>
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
                      {t('analyzer.appliedAssetClass')}
                    </>
                  ) : (
                    t('analyzer.applyAssetClass')
                  )}
                </Button>
              </div>
            </div>

            {/* 4. Severity Assessment */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 flex flex-col justify-between gap-2.5">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                    {t('analyzer.severityTitle')}
                  </h4>
                  <Badge
                    tone={analysis.severity_assessment.suggested_safety_hazard_flag ? 'red' : 'slate'}
                  >
                    <ShieldAlert className="w-3 h-3" aria-hidden="true" />
                    {t('analyzer.baseSeverityLabel', {
                      value: analysis.severity_assessment.base_severity,
                    })}
                  </Badge>
                </div>
                <p className="text-xs font-semibold text-navy-900">
                  {analysis.severity_assessment.suggested_safety_hazard_flag
                    ? t('analyzer.safetyHazardSuggested')
                    : t('analyzer.safetyHazardNotSuggested')}
                </p>
                <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                  {analysis.severity_assessment.reason}
                </p>
              </div>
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
                      {t('analyzer.appliedSafetyFlag')}
                    </>
                  ) : (
                    t('analyzer.applySafetyFlag')
                  )}
                </Button>
              </div>
            </div>

            {/* 5. Priority Recommendation */}
            <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-1.5">
                <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
                  {t('analyzer.priorityTitle')}
                </h4>
                <Badge tone="blue">
                  {t('analyzer.formulaLabel', {
                    version: analysis.priority_recommendation.formula_version,
                  })}
                </Badge>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {priorityMeta && (
                  <Badge tone={priorityMeta.tone}>{priorityMeta.label}</Badge>
                )}
                <span className="text-sm font-bold text-navy-900">
                  {t('analyzer.priorityScoreLabel', {
                    score: Math.round(analysis.priority_recommendation.priority_score),
                  })}
                </span>
              </div>
              <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                {analysis.priority_recommendation.reason}
              </p>
            </div>
          </div>

          {/* 6. Department Recommendation */}
          <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-1">
            <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500 inline-flex items-center gap-1.5">
              <Building2 className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
              {t('analyzer.departmentTitle')}
            </h4>
            {!analysis.department_recommendation.evaluated ? (
              <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                {t('analyzer.departmentNotEvaluated')}
              </p>
            ) : (
              <>
                <p className="text-sm font-semibold text-navy-900 [overflow-wrap:anywhere]">
                  {analysis.department_recommendation.department_name ||
                    t('analyzer.departmentManualTriage')}
                </p>
                <p className="text-xs text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
                  {analysis.department_recommendation.routing_explanation}
                </p>
              </>
            )}
          </div>

          {/* 7. Missing Information Checklist */}
          <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-2">
            <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
              {t('analyzer.missingInfoTitle')}
            </h4>
            {analysis.missing_information.length === 0 ? (
              <p className="text-xs text-civicteal-800 inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                {t('analyzer.missingInfoNone')}
              </p>
            ) : (
              <ul className="space-y-1.5 text-xs">
                {analysis.missing_information.map((item) => (
                  <li
                    key={item.field}
                    className="rounded-md bg-navy-50/60 border border-navy-100 px-2.5 py-2 space-y-0.5"
                  >
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-navy-900">{item.label}</span>
                      {item.is_optional && (
                        <Badge tone="slate" className="text-[10px] px-1.5 py-0">
                          {t('analyzer.optionalBadge')}
                        </Badge>
                      )}
                    </div>
                    <p className="text-navy-600 leading-snug [overflow-wrap:anywhere]">
                      {item.prompt}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* 8. Privacy-Safe Duplicate Warning */}
          <div className="rounded-lg border border-navy-100 bg-white p-3 space-y-2">
            <h4 className="text-[11px] font-semibold uppercase tracking-wide text-navy-500">
              {t('analyzer.duplicatesTitle')}
            </h4>
            {!analysis.duplicate_warning.evaluated ? (
              <p className="text-xs text-navy-600">{t('analyzer.duplicateNotEvaluated')}</p>
            ) : analysis.duplicate_warning.candidates.length === 0 ? (
              <p className="text-xs text-navy-600">{t('analyzer.duplicateNoneFound')}</p>
            ) : (
              <div className="space-y-2">
                <p className="text-xs font-medium text-saffron-800">
                  {t('analyzer.duplicateSummaryCounts', {
                    dups: analysis.duplicate_warning.duplicate_count,
                    rels: analysis.duplicate_warning.related_count,
                  })}
                </p>
                <ul className="space-y-1.5">
                  {analysis.duplicate_warning.candidates.map((cand) => {
                    const st = getStatusDisplay(cand.status);
                    return (
                      <li
                        key={cand.issue_id}
                        className="rounded-md border border-navy-100 bg-navy-50/40 px-2.5 py-2 text-xs space-y-1"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <span className="font-mono text-[11px] font-semibold text-navy-800">
                            {cand.reference_code}
                          </span>
                          <div className="flex flex-wrap items-center gap-1">
                            <Badge
                              tone={cand.relation_type === 'duplicate_of' ? 'saffron' : 'slate'}
                              className="text-[10px] px-1.5 py-0"
                            >
                              {cand.relation_type === 'duplicate_of'
                                ? t('analyzer.duplicateRelationDuplicate')
                                : t('analyzer.duplicateRelationRelated')}
                            </Badge>
                            <Badge tone={st.tone} className="text-[10px] px-1.5 py-0">
                              {st.label}
                            </Badge>
                          </div>
                        </div>
                        <p className="font-medium text-navy-900 [overflow-wrap:anywhere]">
                          {cand.title}
                        </p>
                        <p className="text-[11px] text-navy-500">
                          {t('analyzer.duplicateDistanceLabel', {
                            meters: Math.round(cand.distance_meters),
                          })}{' '}
                          ·{' '}
                          {t('analyzer.duplicateSimilarityLabel', {
                            pct: Math.round(cand.similarity_score * 100),
                          })}
                        </p>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}
            <p className="text-[10px] text-navy-500 leading-snug">
              {analysis.duplicate_warning.note}
            </p>
          </div>

          {/* 9. Analysis Source & Advisory Disclaimer */}
          <div className="rounded-lg border border-navy-100 bg-navy-50/50 px-3 py-2 text-[11px] text-navy-600 space-y-0.5">
            <p className="font-semibold text-navy-700">{t('analyzer.sourceTitle')}</p>
            <p className="leading-relaxed [overflow-wrap:anywhere]">{analysis.disclaimer}</p>
          </div>
        </div>
      )}
    </section>
  );
};
