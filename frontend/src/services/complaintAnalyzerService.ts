import { ApiClientError, apiRequest } from './api';
import type {
  AnalyzerLanguage,
  ComplaintAnalysisRequest,
  ComplaintAnalysisResponse,
} from '../types/complaintAnalyzer';

export interface AnalyzerFriendlyError {
  status: number;
  code: string;
  message: string;
}

const REQUEST_TIMEOUT_MS = 25_000;

/**
 * Send a draft complaint to the authenticated, read-only backend analyzer.
 * Never calls Gemini directly and never logs complaint text or location data.
 */
export async function analyzeComplaint(
  request: ComplaintAnalysisRequest
): Promise<ComplaintAnalysisResponse> {
  const payload: ComplaintAnalysisRequest = {
    title: request.title?.trim() || null,
    description: request.description.trim(),
    language: request.language,
    region_id: request.region_id || null,
    landmark_text: request.landmark_text?.trim() || null,
    has_photo: Boolean(request.has_photo),
    selected_category_id: request.selected_category_id || null,
    selected_asset_class_hint: request.selected_asset_class_hint,
    selected_safety_hazard_flag: Boolean(request.selected_safety_hazard_flag),
  };

  if (
    typeof request.latitude === 'number' &&
    typeof request.longitude === 'number' &&
    Number.isFinite(request.latitude) &&
    Number.isFinite(request.longitude)
  ) {
    payload.latitude = request.latitude;
    payload.longitude = request.longitude;
  }

  const controller = new AbortController();
  const timerId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    return await apiRequest<ComplaintAnalysisResponse>('/ai/complaints/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
  } finally {
    window.clearTimeout(timerId);
  }
}

export function formatAnalyzerError(
  err: unknown,
  language: AnalyzerLanguage
): AnalyzerFriendlyError {
  const isTa = language === 'ta';

  if (err instanceof DOMException && err.name === 'AbortError') {
    return {
      status: 504,
      code: 'REQUEST_TIMEOUT',
      message: isTa
        ? 'பகுப்பாய்வு கோரிக்கை நேரம் முடிந்தது. தயவுசெய்து மீண்டும் முயற்சிக்கவும்.'
        : 'Analysis request timed out. Please try again.',
    };
  }

  if (err instanceof ApiClientError) {
    if (err.status === 401) {
      return {
        status: 401,
        code: err.code,
        message: isTa
          ? 'உங்கள் அமர்வு காலாவதியாகிவிட்டது. புகார் பகுப்பாய்வைப் பயன்படுத்த மீண்டும் உள்நுழையவும்.'
          : 'Your session is missing or expired. Please sign in again to analyze complaints.',
      };
    }
    if (err.status === 403) {
      return {
        status: 403,
        code: err.code,
        message: isTa
          ? 'இந்தக் கணக்கிற்கு புகார் பகுப்பாய்வு அணுகல் அனுமதி இல்லை.'
          : 'Your account does not have permission to run complaint analysis.',
      };
    }
    if (err.status === 422) {
      return {
        status: 422,
        code: err.code,
        message: isTa
          ? 'விளக்கம் குறைந்தது 15 எழுத்துகள் உள்ளதா மற்றும் உள்ளீட்டு விவரங்கள் சரியானவையா என்பதைச் சரிபார்க்கவும்.'
          : 'Please check that your description has at least 15 characters and all provided fields are valid.',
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
        message: isTa
          ? waitSeconds
            ? `மிகவும் அதிகமான பகுப்பாய்வு கோரிக்கைகள். ${waitSeconds} வினாடிகளுக்குப் பிறகு மீண்டும் முயற்சிக்கவும்.`
            : 'மிகவும் அதிகமான பகுப்பாய்வு கோரிக்கைகள். சிறிது நேரத்திற்குப் பிறகு மீண்டும் முயற்சிக்கவும்.'
          : waitSeconds
            ? `Analysis rate limit reached. Please wait about ${waitSeconds} seconds before trying again.`
            : 'Analysis rate limit reached. Please wait a moment before trying again.',
      };
    }
    if (err.status >= 500) {
      return {
        status: err.status,
        code: err.code,
        message: isTa
          ? 'புகார் பகுப்பாய்வு சேவை தற்காலிகமாகக் கிடைக்கவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.'
          : 'The complaint analyzer service is temporarily unavailable. Please try again shortly.',
      };
    }
    return {
      status: err.status,
      code: err.code,
      message: err.message,
    };
  }

  return {
    status: 0,
    code: 'NETWORK_ERROR',
    message: isTa
      ? 'ஜனசேது பின்புலச் சேவையகத்தைத் தொடர்பு கொள்ள முடியவில்லை. இணைப்பைச் சரிபார்த்து மீண்டும் முயற்சிக்கவும்.'
      : 'Unable to reach the JanaSetu backend server. Please check your connection and try again.',
  };
}
