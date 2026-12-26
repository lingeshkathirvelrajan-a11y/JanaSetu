import { ApiClientError, apiRequest } from './api';
import type { AnalyzerLanguage } from '../types/complaintAnalyzer';
import type {
  VisualAnalysisRequest,
  VisualAnalysisResponse,
} from '../types/visualAnalyzer';

export interface VisualAnalyzerFriendlyError {
  status: number;
  code: string;
  message: string;
}

const REQUEST_TIMEOUT_MS = 30_000;
export const MAX_VISUAL_CONTEXT_NOTE_CHARS = 300;

/**
 * Build a privacy-minimal multipart payload for `POST /api/v1/ai/visual/analyze`.
 * Sends strictly `file`, `language`, and optional sanitized `context_note`.
 * Never appends GPS, EXIF, reporter identity, or storage paths, and never logs image data.
 */
export function buildVisualAnalysisFormData(request: VisualAnalysisRequest): FormData {
  const formData = new FormData();
  formData.append('file', request.file);
  formData.append('language', request.language);

  const trimmedNote = request.contextNote?.trim();
  if (trimmedNote) {
    formData.append('context_note', trimmedNote.slice(0, MAX_VISUAL_CONTEXT_NOTE_CHARS));
  }
  return formData;
}

/**
 * Send one selected photograph to the authenticated, read-only backend visual analyzer.
 * Does NOT manually set `Content-Type` so the browser supplies the multipart boundary.
 */
export async function analyzeCivicPhoto(
  request: VisualAnalysisRequest,
  externalSignal?: AbortSignal
): Promise<VisualAnalysisResponse> {
  const formData = buildVisualAnalysisFormData(request);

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
    return await apiRequest<VisualAnalysisResponse>('/ai/visual/analyze', {
      method: 'POST',
      body: formData,
      signal: controller.signal,
    });
  } catch (err: unknown) {
    if (timedOut && err instanceof DOMException && err.name === 'AbortError') {
      throw new DOMException('Visual analysis timed out', 'TimeoutError');
    }
    throw err;
  } finally {
    window.clearTimeout(timerId);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
}

export function formatVisualAnalyzerError(
  err: unknown,
  language: AnalyzerLanguage
): VisualAnalyzerFriendlyError {
  const isTa = language === 'ta';

  if (err instanceof DOMException && err.name === 'TimeoutError') {
    return {
      status: 504,
      code: 'REQUEST_TIMEOUT',
      message: isTa
        ? 'புகைப்படப் பகுப்பாய்வு கோரிக்கை நேரம் முடிந்தது. மீண்டும் முயற்சிக்கவும்.'
        : 'Visual analysis request timed out. Please try again.',
    };
  }

  if (err instanceof ApiClientError) {
    if (err.status === 400) {
      return {
        status: 400,
        code: err.code,
        message: isTa
          ? 'இந்தப் புகைப்படம் ஆதரிக்கப்படவில்லை அல்லது சிதைந்ததாகத் தெரிகிறது. சரியான JPEG, PNG அல்லது WebP படத்தைத் தேர்ந்தெடுக்கவும்.'
          : 'This image is unsupported, mismatched, or corrupted. Please choose a valid JPEG, PNG, or WebP photo.',
      };
    }
    if (err.status === 401) {
      return {
        status: 401,
        code: err.code,
        message: isTa
          ? 'உங்கள் அமர்வு காலாவதியாகிவிட்டது. புகைப்படப் பகுப்பாய்வைப் பயன்படுத்த மீண்டும் உள்நுழையவும்.'
          : 'Your session is missing or expired. Please sign in again to analyze photos.',
      };
    }
    if (err.status === 403) {
      return {
        status: 403,
        code: err.code,
        message: isTa
          ? 'இந்தக் கணக்கிற்குப் புகைப்படப் பகுப்பாய்வு அணுகல் அனுமதி இல்லை.'
          : 'Your account does not have permission to run visual civic issue analysis.',
      };
    }
    if (err.status === 413) {
      return {
        status: 413,
        code: err.code,
        message: isTa
          ? 'தேர்ந்தெடுக்கப்பட்ட படம் 5 MB வரம்பை விடப் பெரியதாக உள்ளது.'
          : 'The selected image exceeds the 5 MB upload size limit.',
      };
    }
    if (err.status === 422) {
      return {
        status: 422,
        code: err.code,
        message: isTa
          ? 'சரியான புகைப்படத்தையும் 300 எழுத்துகளுக்குட்பட்ட குறிப்பையும் சரிபார்க்கவும்.'
          : 'Please ensure a valid image is selected and any optional note is 300 characters or fewer.',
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
            ? `மிகவும் அதிகமான புகைப்படப் பகுப்பாய்வு கோரிக்கைகள். ${waitSeconds} வினாடிகளுக்குப் பிறகு மீண்டும் முயற்சிக்கவும்.`
            : 'மிகவும் அதிகமான புகைப்படப் பகுப்பாய்வு கோரிக்கைகள். சிறிது நேரத்திற்குப் பிறகு மீண்டும் முயற்சிக்கவும்.'
          : waitSeconds
            ? `Visual analysis rate limit reached. Please wait about ${waitSeconds} seconds before trying again.`
            : 'Visual analysis rate limit reached. Please wait a moment before trying again.',
      };
    }
    if (err.status >= 500) {
      return {
        status: err.status,
        code: err.code,
        message: isTa
          ? 'காட்சிப் பகுப்பாய்வு சேவை தற்காலிகமாகக் கிடைக்கவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.'
          : 'The visual analysis service is temporarily unavailable. Please try again shortly.',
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
