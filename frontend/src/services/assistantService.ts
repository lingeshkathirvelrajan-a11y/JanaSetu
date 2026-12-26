import { ApiClientError, apiRequest } from './api';
import {
  MAX_ASSISTANT_HISTORY_TURNS,
  MAX_ASSISTANT_MESSAGE_CHARS,
  type AssistantChatRequest,
  type AssistantChatResponse,
  type AssistantHistoryTurn,
} from '../types/assistant';

export interface AssistantFriendlyError {
  status: number;
  code: string;
  message: string;
  isAuthError: boolean;
}

function sanitizeHistory(history: AssistantHistoryTurn[] = []): AssistantHistoryTurn[] {
  return history
    .map((turn) => ({
      role: turn.role,
      content: turn.content.replace(/\0/g, '').trim().slice(0, MAX_ASSISTANT_MESSAGE_CHARS),
    }))
    .filter((turn) => turn.content.length > 0)
    .slice(-MAX_ASSISTANT_HISTORY_TURNS);
}

export async function sendAssistantMessage(
  request: AssistantChatRequest
): Promise<AssistantChatResponse> {
  const payload: AssistantChatRequest = {
    message: request.message.replace(/\0/g, '').trim().slice(0, MAX_ASSISTANT_MESSAGE_CHARS),
    language: request.language,
    history: sanitizeHistory(request.history),
  };

  return apiRequest<AssistantChatResponse>('/ai/assistant/chat', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function formatAssistantError(err: unknown, language: 'en' | 'ta'): AssistantFriendlyError {
  const isTa = language === 'ta';

  if (err instanceof ApiClientError) {
    if (err.status === 401) {
      return {
        status: 401,
        code: err.code,
        isAuthError: true,
        message: isTa
          ? 'உங்கள் அமர்வு காலாவதியாகிவிட்டது அல்லது நீங்கள் உள்நுழையவில்லை. தொடர மீண்டும் உள்நுழையவும்.'
          : 'Your session is missing or expired. Please sign in again to use JanaSetu AI.',
      };
    }
    if (err.status === 422) {
      return {
        status: 422,
        code: err.code,
        isAuthError: false,
        message: isTa
          ? 'உங்கள் செய்தியைச் சரிபார்க்கவும் (காலியாக இருக்கக் கூடாது, அதிகபட்சம் 1,000 எழுத்துகள்).'
          : 'Please check your message (must not be empty and maximum 1,000 characters).',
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
        isAuthError: false,
        message: isTa
          ? waitSeconds
            ? `மிகவும் அதிகமான கோரிக்கைகள். தயவுசெய்து ${waitSeconds} வினாடிகளுக்குப் பிறகு மீண்டும் முயற்சிக்கவும்.`
            : 'மிகவும் அதிகமான கோரிக்கைகள். சிறிது நேரத்திற்குப் பிறகு மீண்டும் முயற்சிக்கவும்.'
          : waitSeconds
            ? `Rate limit reached. Please wait about ${waitSeconds} seconds before sending another message.`
            : 'Rate limit reached. Please wait a moment before sending another message.',
      };
    }
    if (err.status >= 500) {
      return {
        status: err.status,
        code: err.code,
        isAuthError: false,
        message: isTa
          ? 'உதவியாளர் சேவை தற்காலிகமாகக் கிடைக்கவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயற்சிக்கவும்.'
          : 'The assistant service is temporarily unavailable. Please try again shortly.',
      };
    }
    return {
      status: err.status,
      code: err.code,
      isAuthError: false,
      message: err.message,
    };
  }

  return {
    status: 0,
    code: 'NETWORK_ERROR',
    isAuthError: false,
    message: isTa
      ? 'ஜனசேது பின்புலச் சேவையகத்தைத் தொடர்பு கொள்ள முடியவில்லை. உங்கள் இணைய இணைப்பைச் சரிபார்க்கவும்.'
      : 'Unable to reach the JanaSetu backend server. Please check that the API is running and try again.',
  };
}
