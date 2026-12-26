import { ApiClientError, apiRequest } from './api';
import type {
  PredictionExplainRequest,
  PredictionLanguage,
  PredictionNarrativeOut,
  PredictionOverviewOut,
  PredictionOverviewParams,
} from '../types/prediction';

export interface PredictionFriendlyError {
  status: number;
  code: string;
  message: string;
  retryAfterSeconds: number | null;
}

const REQUEST_TIMEOUT_MS = 30_000;

/**
 * Fetch deterministic, read-only scoped predictions and heuristic risk scores.
 */
export async function fetchPredictionOverview(
  params?: PredictionOverviewParams,
  externalSignal?: AbortSignal
): Promise<PredictionOverviewOut> {
  const query = new URLSearchParams();
  if (typeof params?.window_days === 'number') {
    query.set('window_days', String(params.window_days));
  }
  if (typeof params?.forecast_days === 'number') {
    query.set('forecast_days', String(params.forecast_days));
  }
  const qs = query.toString();
  return apiRequest<PredictionOverviewOut>(
    `/gov/intelligence/predictions/overview${qs ? `?${qs}` : ''}`,
    { signal: externalSignal }
  );
}

/**
 * Request an opt-in bilingual AI/fallback summary explaining anonymized
 * scoped prediction aggregates. Never called automatically on page load.
 */
export async function explainPredictions(
  payload: PredictionExplainRequest,
  externalSignal?: AbortSignal
): Promise<PredictionNarrativeOut> {
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timerId = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  try {
    return await apiRequest<PredictionNarrativeOut>('/gov/intelligence/predictions/explain', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
  } catch (err: unknown) {
    if (timedOut && err instanceof DOMException && err.name === 'AbortError') {
      throw new DOMException('Prediction summary request timed out', 'TimeoutError');
    }
    throw err;
  } finally {
    window.clearTimeout(timerId);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

export function formatPredictionError(
  err: unknown,
  language: PredictionLanguage
): PredictionFriendlyError {
  const isTa = language === 'ta';

  if (err instanceof DOMException && err.name === 'TimeoutError') {
    return {
      status: 504,
      code: 'REQUEST_TIMEOUT',
      retryAfterSeconds: null,
      message: isTa
        ? 'முன்கணிப்பு சுருக்கக் கோரிக்கை நேரம் முடிந்தது. மீண்டும் முயற்சிக்கவும்.'
        : 'The prediction request timed out. Please try again.',
    };
  }

  if (err instanceof ApiClientError) {
    if (err.status === 401) {
      return {
        status: 401,
        code: err.code,
        retryAfterSeconds: null,
        message: isTa
          ? 'உங்கள் அமர்வு காலாவதியாகிவிட்டது. முன்கணிப்பு நுண்ணறிவைப் பார்க்க மீண்டும் உள்நுழையவும்.'
          : 'Your session is missing or expired. Please sign in again to view predictive intelligence.',
      };
    }
    if (err.status === 403) {
      return {
        status: 403,
        code: err.code,
        retryAfterSeconds: null,
        message: isTa
          ? 'வரம்புக்குட்பட்ட முன்கணிப்பு நுண்ணறிவைப் பார்க்க இந்தக் கணக்கிற்கு அனுமதி இல்லை.'
          : 'Your account does not have permission to access scoped predictive intelligence.',
      };
    }
    if (err.status === 422) {
      return {
        status: 422,
        code: err.code,
        retryAfterSeconds: null,
        message: isTa
          ? 'தேர்ந்தெடுக்கப்பட்ட கால அளவு அல்லது மொழி அளவுருக்கள் தவறாக உள்ளன.'
          : 'The selected window, forecast horizon, or language parameter is invalid.',
      };
    }
    if (err.status === 429) {
      const details = err.details as { retry_after_seconds?: number } | undefined;
      const waitSeconds =
        typeof details?.retry_after_seconds === 'number' && details.retry_after_seconds > 0
          ? Math.ceil(details.retry_after_seconds)
          : null;
      return {
        status: 429,
        code: err.code,
        retryAfterSeconds: waitSeconds,
        message: isTa
          ? waitSeconds
            ? `AI சுருக்கக் கோரிக்கை வரம்பை அடைந்துவிட்டீர்கள். ${waitSeconds} வினாடிகளுக்குப் பிறகு மீண்டும் முயற்சிக்கவும்.`
            : 'AI சுருக்கக் கோரிக்கை வரம்பை அடைந்துவிட்டீர்கள். சிறிது நேரத்திற்குப் பிறகு மீண்டும் முயற்சிக்கவும்.'
          : waitSeconds
            ? `AI summary rate limit reached. Please wait about ${waitSeconds} seconds before trying again.`
            : 'AI summary rate limit reached. Please wait a moment before trying again.',
      };
    }
    if (err.status >= 500) {
      return {
        status: err.status,
        code: err.code,
        retryAfterSeconds: null,
        message: isTa
          ? 'முன்கணிப்பு சேவை தற்காலிகமாகக் கிடைக்கவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.'
          : 'The predictive intelligence service is temporarily unavailable. Please try again shortly.',
      };
    }
    return {
      status: err.status,
      code: err.code,
      retryAfterSeconds: null,
      message: err.message,
    };
  }

  return {
    status: 0,
    code: 'NETWORK_ERROR',
    retryAfterSeconds: null,
    message: isTa
      ? 'ஜனசேது பின்புலச் சேவையகத்தைத் தொடர்பு கொள்ள முடியவில்லை. இணைப்பைச் சரிபார்த்து மீண்டும் முயற்சிக்கவும்.'
      : 'Unable to reach the JanaSetu backend server. Please check your connection and try again.',
  };
}
