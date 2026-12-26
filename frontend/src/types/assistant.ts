export type AssistantLanguage = 'en' | 'ta';

export type AssistantRole = 'user' | 'assistant';

export type AssistantSourceMode = 'llm' | 'knowledge_base_fallback';

export const MAX_ASSISTANT_MESSAGE_CHARS = 1000;
export const MAX_ASSISTANT_HISTORY_TURNS = 6;

export interface AssistantHistoryTurn {
  role: AssistantRole;
  content: string;
}

export interface AssistantChatRequest {
  message: string;
  history?: AssistantHistoryTurn[];
  language: AssistantLanguage;
}

export interface AssistantSourceRef {
  id: string;
  title: string;
}

export interface AssistantChatResponse {
  reply: string;
  language: AssistantLanguage;
  is_advisory: boolean;
  source_mode: AssistantSourceMode;
  fallback_reason: string | null;
  sources: AssistantSourceRef[];
  model: string | null;
  disclaimer: string;
}
