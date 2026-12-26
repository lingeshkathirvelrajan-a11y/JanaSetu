import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Bot,
  Loader2,
  Lock,
  Send,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { Badge } from './Badge';
import { Button } from './Button';
import { useAuth } from '../features/auth/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import {
  formatAssistantError,
  sendAssistantMessage,
  type AssistantFriendlyError,
} from '../services/assistantService';
import {
  MAX_ASSISTANT_HISTORY_TURNS,
  MAX_ASSISTANT_MESSAGE_CHARS,
  type AssistantHistoryTurn,
  type AssistantSourceMode,
  type AssistantSourceRef,
} from '../types/assistant';
import { cn } from '../utils/cn';

const OPEN_EVENT_NAME = 'janasetu:open-assistant';

export function openCivicAssistant(): void {
  window.dispatchEvent(new CustomEvent(OPEN_EVENT_NAME));
}

interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sourceMode?: AssistantSourceMode;
  fallbackReason?: string | null;
  sources?: AssistantSourceRef[];
  disclaimer?: string;
  isAdvisory?: boolean;
  model?: string | null;
}

/**
 * Safely render basic inline formatting (`**bold**`, `` `code` ``, newlines)
 * as pure React nodes — never uses `dangerouslySetInnerHTML`.
 */
function renderSafeLine(line: string, lineKey: string): React.ReactNode {
  const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return (
    <React.Fragment key={lineKey}>
      {parts.map((part, idx) => {
        if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
          return (
            <strong key={`${lineKey}-b-${idx}`} className="font-semibold text-navy-900">
              {part.slice(2, -2)}
            </strong>
          );
        }
        if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
          return (
            <code
              key={`${lineKey}-c-${idx}`}
              className="rounded bg-navy-50 px-1 py-0.5 font-mono text-[11px] text-navy-800 border border-navy-100"
            >
              {part.slice(1, -1)}
            </code>
          );
        }
        return <React.Fragment key={`${lineKey}-t-${idx}`}>{part}</React.Fragment>;
      })}
    </React.Fragment>
  );
}

function renderSafeMessage(content: string): React.ReactNode {
  const lines = content.split('\n');
  return (
    <div className="space-y-1 break-words">
      {lines.map((line, idx) => {
        if (!line.trim()) {
          return <div key={`sp-${idx}`} className="h-1" aria-hidden="true" />;
        }
        return (
          <p key={`ln-${idx}`} className="leading-relaxed">
            {renderSafeLine(line, `ln-${idx}`)}
          </p>
        );
      })}
    </div>
  );
}

function nextMessageId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export const CivicAssistantWidget: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const { language, setLanguage, savingLanguage, t } = useLanguage();

  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<AssistantFriendlyError | null>(null);
  const [failedPrompt, setFailedPrompt] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const activeUserIdRef = useRef<string | null>(null);

  const suggestedQuestions = useMemo(
    () => [
      t('assistant.promptReportPothole'),
      t('assistant.promptTrackComplaint'),
      t('assistant.promptPendingVerification'),
      t('assistant.promptUploadEvidence'),
      t('assistant.promptDisputeResolved'),
      t('assistant.promptAvailableServices'),
    ],
    [t]
  );

  // Listen for contextual "Ask JanaSetu AI" trigger from dashboard buttons
  useEffect(() => {
    const handleOpen = () => setIsOpen(true);
    window.addEventListener(OPEN_EVENT_NAME, handleOpen);
    return () => window.removeEventListener(OPEN_EVENT_NAME, handleOpen);
  }, []);

  // Clear conversation history cleanly on sign-out or account switch
  useEffect(() => {
    const currentId = isAuthenticated && user ? user.id : null;
    if (activeUserIdRef.current !== null && activeUserIdRef.current !== currentId) {
      setMessages([]);
      setInputValue('');
      setError(null);
      setFailedPrompt(null);
    }
    activeUserIdRef.current = currentId;
  }, [isAuthenticated, user]);

  // Escape key closes panel
  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen]);

  // Auto-scroll to newest message
  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
    }
  }, [isOpen, messages, sending]);

  // Focus input when opened while authenticated
  useEffect(() => {
    if (isOpen && isAuthenticated) {
      window.setTimeout(() => inputRef.current?.focus(), 60);
    }
  }, [isOpen, isAuthenticated]);

  const submitMessage = useCallback(
    async (rawText: string) => {
      const cleaned = rawText.trim();
      if (!cleaned || sending || !isAuthenticated) return;
      if (cleaned.length > MAX_ASSISTANT_MESSAGE_CHARS) {
        setError({
          status: 422,
          code: 'MESSAGE_TOO_LONG',
          isAuthError: false,
          message:
            language === 'ta'
              ? `செய்தி அதிகபட்சம் ${MAX_ASSISTANT_MESSAGE_CHARS} எழுத்துகளாக இருக்க வேண்டும்.`
              : `Message must be ${MAX_ASSISTANT_MESSAGE_CHARS} characters or fewer.`,
        });
        return;
      }

      const historySnapshot: AssistantHistoryTurn[] = messages
        .slice(-MAX_ASSISTANT_HISTORY_TURNS)
        .map((msg) => ({ role: msg.role, content: msg.content }));

      const userMsg: ChatMessage = {
        id: nextMessageId('user'),
        role: 'user',
        content: cleaned,
      };

      setError(null);
      setFailedPrompt(null);
      setInputValue('');
      setSending(true);

      try {
        const res = await sendAssistantMessage({
          message: cleaned,
          language,
          history: historySnapshot,
        });

        const assistantMsg: ChatMessage = {
          id: nextMessageId('assistant'),
          role: 'assistant',
          content: res.reply,
          sourceMode: res.source_mode,
          fallbackReason: res.fallback_reason,
          sources: res.sources,
          disclaimer: res.disclaimer,
          isAdvisory: res.is_advisory,
          model: res.model,
        };
        setMessages((prev) => [...prev, userMsg, assistantMsg]);
      } catch (err: unknown) {
        // Keep all previous conversation messages intact without polluting history with failed turns.
        setFailedPrompt(cleaned);
        setError(formatAssistantError(err, language));
      } finally {
        setSending(false);
      }
    },
    [isAuthenticated, language, messages, sending]
  );

  const handleFormSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    void submitMessage(inputValue);
  };

  const handleInputKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void submitMessage(inputValue);
    }
  };

  const handleClear = () => {
    setMessages([]);
    setError(null);
    setFailedPrompt(null);
    setInputValue('');
    inputRef.current?.focus();
  };

  const charCount = inputValue.length;
  const nearLimit = charCount >= 800;

  return (
    <>
      {/* Expandable Chat Panel */}
      {isOpen && (
        <section
          role="dialog"
          aria-modal="false"
          aria-label={`${t('assistant.title')} — ${t('assistant.subtitle')}`}
          className="fixed bottom-20 right-4 sm:bottom-24 sm:right-6 z-50 w-[calc(100vw-2rem)] sm:w-[400px] max-w-[400px] h-[min(580px,calc(100vh-7rem))] rounded-2xl border border-navy-200 bg-[#f6f7f9] shadow-2xl flex flex-col overflow-hidden"
        >
          {/* Header */}
          <div className="bg-navy-900 text-white px-4 py-3 flex items-center justify-between gap-2 shrink-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-9 h-9 rounded-xl bg-civicteal-500/20 border border-civicteal-400/40 flex items-center justify-center shrink-0">
                <Bot className="w-5 h-5 text-civicteal-200" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <h2 className="text-sm font-bold leading-tight truncate">
                  {t('assistant.title')}
                </h2>
                <p className="text-[11px] text-navy-200 truncate">{t('assistant.subtitle')}</p>
              </div>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              {/* Integrated EN / தமிழ் switcher backed by LanguageContext */}
              <div
                className="inline-flex rounded-md border border-navy-700 bg-navy-800 p-0.5 text-[10px] font-semibold"
                role="group"
                aria-label={t('nav.languageSwitcherLabel')}
              >
                <button
                  type="button"
                  disabled={savingLanguage}
                  aria-pressed={language === 'en'}
                  onClick={() => void setLanguage('en')}
                  className={cn(
                    'px-1.5 py-0.5 rounded transition-colors',
                    language === 'en'
                      ? 'bg-white text-navy-900'
                      : 'text-navy-200 hover:text-white'
                  )}
                >
                  EN
                </button>
                <button
                  type="button"
                  disabled={savingLanguage}
                  aria-pressed={language === 'ta'}
                  onClick={() => void setLanguage('ta')}
                  className={cn(
                    'px-1.5 py-0.5 rounded transition-colors',
                    language === 'ta'
                      ? 'bg-white text-navy-900'
                      : 'text-navy-200 hover:text-white'
                  )}
                >
                  தமிழ்
                </button>
              </div>

              {isAuthenticated && messages.length > 0 && (
                <button
                  type="button"
                  onClick={handleClear}
                  aria-label={t('assistant.clearChatLabel')}
                  title={t('assistant.clearChatLabel')}
                  className="p-1.5 rounded-lg text-navy-200 hover:text-white hover:bg-navy-800 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-400"
                >
                  <Trash2 className="w-4 h-4" aria-hidden="true" />
                </button>
              )}

              <button
                type="button"
                onClick={() => setIsOpen(false)}
                aria-label={t('assistant.closePanelLabel')}
                className="p-1.5 rounded-lg text-navy-200 hover:text-white hover:bg-navy-800 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-400"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Body */}
          {!isAuthenticated ? (
            <div className="flex-1 overflow-y-auto p-5 flex flex-col justify-center items-center text-center gap-4">
              <div className="w-12 h-12 rounded-full bg-navy-100 text-navy-700 flex items-center justify-center">
                <Lock className="w-5 h-5" aria-hidden="true" />
              </div>
              <div className="space-y-1.5 max-w-xs">
                <h3 className="text-sm font-bold text-navy-900">
                  {t('assistant.signInRequiredTitle')}
                </h3>
                <p className="text-xs text-navy-600 leading-relaxed">
                  {t('assistant.signInRequiredBody')}
                </p>
              </div>
              <Link to="/login" onClick={() => setIsOpen(false)}>
                <Button variant="primary" size="sm">
                  {t('assistant.signInAction')}
                </Button>
              </Link>
              <div className="w-full pt-4 border-t border-navy-200/70 text-left">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-navy-500 mb-2">
                  {t('assistant.suggestedLabel')}
                </p>
                <ul className="space-y-1.5 text-xs text-navy-600">
                  {suggestedQuestions.slice(0, 3).map((prompt) => (
                    <li key={prompt} className="truncate">
                      • {prompt}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <>
              <div
                className="flex-1 overflow-y-auto overflow-x-hidden px-3.5 py-4 space-y-3"
                aria-live="polite"
                aria-relevant="additions"
              >
                {/* Welcome Card */}
                <div className="rounded-xl border border-navy-100 bg-white p-3.5 shadow-sm">
                  <div className="flex items-start gap-2.5">
                    <div className="w-7 h-7 rounded-lg bg-civicteal-50 text-civicteal-700 flex items-center justify-center shrink-0 mt-0.5">
                      <Sparkles className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-navy-900">
                        {t('assistant.welcomeTitle')}
                      </p>
                      <p className="text-[11px] text-navy-600 mt-1 leading-relaxed">
                        {t('assistant.welcomeBody')}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Suggested Questions (visible before conversation starts) */}
                {messages.length === 0 && (
                  <div className="space-y-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-navy-500 px-1">
                      {t('assistant.suggestedLabel')}
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {suggestedQuestions.map((question) => (
                        <button
                          key={question}
                          type="button"
                          disabled={sending}
                          onClick={() => void submitMessage(question)}
                          className="text-left text-[11px] font-medium text-navy-700 bg-white border border-navy-200 hover:border-civicteal-400 hover:bg-civicteal-50/60 hover:text-civicteal-900 rounded-lg px-2.5 py-1.5 transition-colors disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500"
                        >
                          {question}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Conversation Thread */}
                {messages.map((msg) =>
                  msg.role === 'user' ? (
                    <div key={msg.id} className="flex justify-end">
                      <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-navy-800 text-white px-3.5 py-2.5 text-xs leading-relaxed shadow-sm [overflow-wrap:anywhere]">
                        {msg.content}
                      </div>
                    </div>
                  ) : (
                    <div key={msg.id} className="flex justify-start">
                      <div className="max-w-[92%] rounded-2xl rounded-bl-sm bg-white border border-navy-100 px-3.5 py-2.5 text-xs text-navy-800 shadow-sm space-y-2 [overflow-wrap:anywhere]">
                        <div className="flex flex-wrap items-center gap-1.5">
                          {msg.sourceMode === 'llm' ? (
                            <Badge tone="teal" className="text-[10px] px-2 py-0">
                              <Sparkles className="w-2.5 h-2.5" aria-hidden="true" />
                              {t('assistant.modeLlmBadge')}
                            </Badge>
                          ) : (
                            <Badge tone="saffron" className="text-[10px] px-2 py-0">
                              {t('assistant.modeFallbackBadge')}
                            </Badge>
                          )}
                          {msg.isAdvisory && (
                            <Badge tone="slate" className="text-[10px] px-2 py-0">
                              {t('assistant.advisoryBadge')}
                            </Badge>
                          )}
                        </div>

                        {renderSafeMessage(msg.content)}

                        {msg.sources && msg.sources.length > 0 && (
                          <div className="pt-1.5 border-t border-navy-100 flex flex-wrap items-center gap-1">
                            <span className="text-[10px] font-semibold text-navy-500 mr-0.5">
                              {t('assistant.sourcesLabel')}:
                            </span>
                            {msg.sources.map((src) => (
                              <span
                                key={src.id}
                                className="inline-block rounded bg-navy-50 px-1.5 py-0.5 text-[10px] text-navy-700 border border-navy-100"
                              >
                                {src.title}
                              </span>
                            ))}
                          </div>
                        )}

                        {msg.disclaimer && (
                          <p className="text-[10px] text-navy-500 leading-snug pt-0.5">
                            {msg.disclaimer}
                          </p>
                        )}
                      </div>
                    </div>
                  )
                )}

                {/* Loading indicator */}
                {sending && (
                  <div className="flex justify-start" role="status" aria-live="polite">
                    <div className="inline-flex items-center gap-2 rounded-2xl rounded-bl-sm bg-white border border-navy-100 px-3.5 py-2.5 text-xs text-navy-600 shadow-sm">
                      <Loader2 className="w-3.5 h-3.5 animate-spin text-civicteal-600" aria-hidden="true" />
                      <span>{t('assistant.thinkingLabel')}</span>
                    </div>
                  </div>
                )}

                {/* Inline Error Feedback (preserves conversation) */}
                {error && (
                  <div
                    role="alert"
                    className="rounded-xl border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-900 space-y-2"
                  >
                    <div className="flex items-start gap-2">
                      <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <p className="flex-1 leading-snug">{error.message}</p>
                      <button
                        type="button"
                        aria-label={t('common.close')}
                        onClick={() => {
                          setError(null);
                          setFailedPrompt(null);
                        }}
                        className="text-red-700 hover:text-red-900 font-semibold shrink-0"
                      >
                        <X className="w-3.5 h-3.5" aria-hidden="true" />
                      </button>
                    </div>
                    <div className="flex flex-wrap items-center gap-3 pl-6">
                      {failedPrompt && !error.isAuthError && (
                        <button
                          type="button"
                          disabled={sending}
                          onClick={() => void submitMessage(failedPrompt)}
                          className="font-semibold text-red-800 underline hover:text-red-950 disabled:opacity-50"
                        >
                          {t('assistant.retryLabel')}
                        </button>
                      )}
                      {error.isAuthError && (
                        <Link
                          to="/login"
                          onClick={() => setIsOpen(false)}
                          className="font-semibold text-red-800 underline hover:text-red-950"
                        >
                          {t('assistant.signInAction')}
                        </Link>
                      )}
                    </div>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>

              {/* Input Composer */}
              <form
                onSubmit={handleFormSubmit}
                className="border-t border-navy-100 bg-white px-3 py-2.5 shrink-0 space-y-1.5"
              >
                <div className="flex items-end gap-2">
                  <textarea
                    ref={inputRef}
                    rows={1}
                    maxLength={MAX_ASSISTANT_MESSAGE_CHARS}
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={handleInputKeyDown}
                    disabled={sending}
                    aria-label={t('assistant.inputPlaceholder')}
                    placeholder={t('assistant.inputPlaceholder')}
                    className="flex-1 resize-none rounded-xl border border-navy-200 bg-navy-50/40 px-3 py-2 text-xs text-navy-900 placeholder:text-navy-400 focus:bg-white focus:border-civicteal-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 max-h-24 disabled:opacity-60"
                  />
                  <Button
                    type="submit"
                    variant="secondary"
                    size="sm"
                    disabled={sending || !inputValue.trim()}
                    aria-label={t('assistant.sendLabel')}
                    className="h-8 w-8 p-0 rounded-xl shrink-0"
                  >
                    <Send className="w-3.5 h-3.5" aria-hidden="true" />
                  </Button>
                </div>
                <div className="flex items-center justify-between gap-2 px-1 text-[10px] text-navy-500">
                  <span className="truncate">{t('assistant.enterHint')}</span>
                  {nearLimit && (
                    <span className="font-mono text-saffron-700 shrink-0">
                      {t('assistant.charLimitWarning', {
                        count: charCount,
                        max: MAX_ASSISTANT_MESSAGE_CHARS,
                      })}
                    </span>
                  )}
                </div>
              </form>
            </>
          )}
        </section>
      )}

      {/* Floating Launcher Button */}
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-expanded={isOpen}
        aria-label={isOpen ? t('assistant.closePanelLabel') : t('assistant.openPanelLabel')}
        className="fixed bottom-4 right-4 sm:bottom-6 sm:right-6 z-50 inline-flex items-center gap-2 rounded-full bg-navy-900 text-white px-4 py-3 text-xs font-semibold shadow-xl border border-navy-700 hover:bg-navy-800 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-2"
      >
        {isOpen ? (
          <X className="w-4 h-4" aria-hidden="true" />
        ) : (
          <>
            <span className="relative flex h-4 w-4 items-center justify-center">
              <Bot className="w-4 h-4 text-civicteal-300" aria-hidden="true" />
            </span>
            <span className="hidden sm:inline">{t('assistant.launcherLabel')}</span>
          </>
        )}
      </button>
    </>
  );
};
