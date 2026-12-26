import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, CheckCheck, CheckCircle2, RefreshCw } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { ErrorBanner, LoadingState } from '../components/FeedbackStates';
import { useNotifications } from '../features/notifications/NotificationContext';
import { useLanguage } from '../contexts/LanguageContext';
import {
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../services/notificationService';
import type { NotificationItem } from '../types/notification';
import { cn } from '../utils/cn';
import { formatDateTime } from '../utils/issueDisplay';

const PAGE_SIZE = 20;

interface FeedbackMessage {
  tone: 'success' | 'error';
  text: string;
}

export const NotificationsPage: React.FC = () => {
  const { unreadCount, syncUnreadCount, refreshUnreadCount } = useNotifications();
  const { t } = useLanguage();

  const [items, setItems] = useState<NotificationItem[]>([]);
  const [total, setTotal] = useState(0);
  const [unreadOnly, setUnreadOnly] = useState(false);

  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const [markingIds, setMarkingIds] = useState<Set<string>>(() => new Set());
  const [markingAll, setMarkingAll] = useState(false);

  const markingIdsRef = useRef<Set<string>>(new Set());
  const markingAllRef = useRef(false);
  const requestSeqRef = useRef(0);

  const fetchList = useCallback(
    async (options: { offset: number; append: boolean; filterUnread: boolean }) => {
      const seq = ++requestSeqRef.current;
      if (options.append) {
        setLoadingMore(true);
      } else {
        setLoading(true);
      }

      try {
        const res = await listNotifications({
          limit: PAGE_SIZE,
          offset: options.offset,
          unreadOnly: options.filterUnread,
        });
        if (seq !== requestSeqRef.current) return;

        setItems((prev) => {
          if (!options.append) return res.items;
          const seen = new Set(prev.map((n) => n.id));
          return [...prev, ...res.items.filter((n) => !seen.has(n.id))];
        });
        setTotal(res.total);
        syncUnreadCount(res.unread_count);
        setError(null);
      } catch (err: unknown) {
        if (seq !== requestSeqRef.current) return;
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load notifications. Please try again.'
        );
      } finally {
        if (seq === requestSeqRef.current) {
          setLoading(false);
          setLoadingMore(false);
        }
      }
    },
    [syncUnreadCount]
  );

  useEffect(() => {
    void fetchList({ offset: 0, append: false, filterUnread: unreadOnly });
  }, [fetchList, unreadOnly]);

  const handleRefresh = () => {
    setFeedback(null);
    void fetchList({ offset: 0, append: false, filterUnread: unreadOnly });
  };

  const handleFilterChange = (nextUnreadOnly: boolean) => {
    if (nextUnreadOnly === unreadOnly) return;
    setFeedback(null);
    setUnreadOnly(nextUnreadOnly);
  };

  const handleLoadMore = () => {
    if (loadingMore || items.length >= total) return;
    void fetchList({ offset: items.length, append: true, filterUnread: unreadOnly });
  };

  const handleMarkOneRead = async (item: NotificationItem) => {
    if (item.is_read || markingIdsRef.current.has(item.id) || markingAllRef.current) {
      return;
    }

    markingIdsRef.current.add(item.id);
    setMarkingIds(new Set(markingIdsRef.current));
    setFeedback(null);

    try {
      await markNotificationRead(item.id);
      setFeedback({ tone: 'success', text: t('notifications.markedOneSuccess') });
      await Promise.all([
        fetchList({ offset: 0, append: false, filterUnread: unreadOnly }),
        refreshUnreadCount(),
      ]);
    } catch (err: unknown) {
      setFeedback({
        tone: 'error',
        text:
          err instanceof Error
            ? err.message
            : 'Could not mark notification as read. Please try again.',
      });
    } finally {
      markingIdsRef.current.delete(item.id);
      setMarkingIds(new Set(markingIdsRef.current));
    }
  };

  const handleMarkAllRead = async () => {
    if (unreadCount === 0 || markingAllRef.current) return;

    markingAllRef.current = true;
    setMarkingAll(true);
    setFeedback(null);

    try {
      const res = await markAllNotificationsRead();
      const label =
        res.updated_count === 1
          ? t('notifications.markedAllOne')
          : t('notifications.markedAllMany', { count: res.updated_count });
      setFeedback({ tone: 'success', text: label });
      await Promise.all([
        fetchList({ offset: 0, append: false, filterUnread: unreadOnly }),
        refreshUnreadCount(),
      ]);
    } catch (err: unknown) {
      setFeedback({
        tone: 'error',
        text:
          err instanceof Error
            ? err.message
            : 'Could not mark all notifications as read. Please try again.',
      });
    } finally {
      markingAllRef.current = false;
      setMarkingAll(false);
    }
  };

  const hasMore = items.length < total;

  return (
    <DashboardLayout
      title={t('notifications.title')}
      subtitle={t('notifications.subtitle')}
      portalLabel={t('notifications.portalLabel')}
      portalTone="navy"
    >
      <div className="space-y-5">
        {/* Controls bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={unreadCount > 0 ? 'saffron' : 'teal'}>
              {unreadCount > 0
                ? t('notifications.unreadCountLabel', { count: unreadCount })
                : t('notifications.allCaughtUp')}
            </Badge>
            <div
              role="group"
              aria-label={t('common.filter')}
              className="inline-flex rounded-lg border border-navy-200 bg-white p-0.5"
            >
              <button
                type="button"
                aria-pressed={!unreadOnly}
                onClick={() => handleFilterChange(false)}
                className={cn(
                  'px-3 py-1.5 text-xs font-medium rounded-md transition-colors',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-500',
                  !unreadOnly
                    ? 'bg-navy-800 text-white'
                    : 'text-navy-700 hover:bg-navy-50'
                )}
              >
                {t('notifications.all')}
              </button>
              <button
                type="button"
                aria-pressed={unreadOnly}
                onClick={() => handleFilterChange(true)}
                className={cn(
                  'px-3 py-1.5 text-xs font-medium rounded-md transition-colors',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-500',
                  unreadOnly
                    ? 'bg-navy-800 text-white'
                    : 'text-navy-700 hover:bg-navy-50'
                )}
              >
                {t('notifications.unreadOnly')}
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={handleRefresh}
              disabled={loading || markingAll}
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              {t('common.refresh')}
            </Button>
            {unreadCount > 0 && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => void handleMarkAllRead()}
                disabled={markingAll || loading}
              >
                <CheckCheck className="w-3.5 h-3.5" aria-hidden="true" />
                {markingAll ? t('notifications.markingAll') : t('notifications.markAllAsRead')}
              </Button>
            )}
          </div>
        </div>

        {/* Mutation feedback */}
        {feedback && feedback.tone === 'success' && (
          <div
            role="status"
            className="rounded-lg border border-civicteal-100 bg-civicteal-50 px-4 py-2.5 text-sm text-civicteal-900 flex items-center gap-2"
          >
            <CheckCircle2 className="w-4 h-4 shrink-0 text-civicteal-700" aria-hidden="true" />
            <span>{feedback.text}</span>
          </div>
        )}
        {feedback && feedback.tone === 'error' && (
          <ErrorBanner title={t('notifications.updateFailedTitle')} message={feedback.text} />
        )}

        {/* Notification list card */}
        <Card>
          <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Bell className="w-4 h-4 text-saffron-600 shrink-0" aria-hidden="true" />
              <h2 className="text-base font-semibold text-navy-900">
                {unreadOnly ? t('notifications.unreadHeading') : t('notifications.allHeading')}
              </h2>
            </div>
            <p className="text-xs text-navy-500">
              {total > 0
                ? `${items.length} ${t('common.of')} ${total}`
                : t('citizen.newestFirst')}
            </p>
          </CardHeader>

          <CardContent className="p-0">
            {loading && <LoadingState label={t('notifications.loading')} />}

            {!loading && error && (
              <div className="p-5 space-y-3">
                <ErrorBanner title={t('notifications.loadErrorTitle')} message={error} />
                <Button variant="outline" size="sm" onClick={handleRefresh}>
                  {t('common.retry')}
                </Button>
              </div>
            )}

            {!loading && !error && items.length === 0 && (
              <div className="px-6 py-12 text-center space-y-3">
                <div className="mx-auto w-11 h-11 rounded-full bg-navy-50 text-navy-500 flex items-center justify-center">
                  <Bell className="w-5 h-5" aria-hidden="true" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-navy-900">
                    {unreadOnly
                      ? t('notifications.emptyUnreadTitle')
                      : t('notifications.emptyAllTitle')}
                  </p>
                  <p className="text-xs text-navy-500 mt-1 max-w-md mx-auto">
                    {unreadOnly
                      ? t('notifications.emptyUnreadDesc')
                      : t('notifications.emptyAllDesc')}
                  </p>
                </div>
                {unreadOnly && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleFilterChange(false)}
                  >
                    {t('notifications.showAll')}
                  </Button>
                )}
              </div>
            )}

            {!loading && !error && items.length > 0 && (
              <ul className="divide-y divide-navy-100" aria-label={t('notifications.title')}>
                {items.map((item) => {
                  const isMarking = markingIds.has(item.id);
                  return (
                    <li
                      key={item.id}
                      className={cn(
                        'transition-colors',
                        item.is_read ? 'bg-white' : 'bg-saffron-50/40 border-l-4 border-l-saffron-500'
                      )}
                    >
                      {item.is_read ? (
                        <div className="px-4 sm:px-5 py-4 space-y-1.5 min-w-0">
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <h3 className="text-sm font-medium text-navy-900 break-words min-w-0">
                              {item.title}
                            </h3>
                            <div className="flex items-center gap-2 shrink-0">
                              <Badge tone="slate">{t('notifications.read')}</Badge>
                            </div>
                          </div>
                          <p className="text-sm text-navy-600 break-words leading-relaxed">
                            {item.body}
                          </p>
                          <p className="text-xs text-navy-500">
                            <time dateTime={item.created_at}>
                              {formatDateTime(item.created_at)}
                            </time>
                          </p>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void handleMarkOneRead(item)}
                          disabled={isMarking || markingAll}
                          aria-label={`${item.title}. ${t('notifications.unread')}. ${t('notifications.clickToMarkRead')}.`}
                          className={cn(
                            'w-full text-left px-4 sm:px-5 py-4 space-y-1.5 min-w-0 transition-colors',
                            'hover:bg-saffron-50/80 disabled:opacity-70 disabled:cursor-wait',
                            'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-navy-500'
                          )}
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <h3 className="text-sm font-semibold text-navy-900 break-words min-w-0 flex items-center gap-2">
                              <span
                                className="w-2 h-2 rounded-full bg-saffron-600 shrink-0"
                                aria-hidden="true"
                              />
                              <span className="break-words min-w-0">{item.title}</span>
                            </h3>
                            <div className="flex items-center gap-2 shrink-0">
                              <Badge tone="saffron">{t('notifications.unread')}</Badge>
                            </div>
                          </div>
                          <p className="text-sm text-navy-700 break-words leading-relaxed">
                            {item.body}
                          </p>
                          <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
                            <p className="text-xs text-navy-500">
                              <time dateTime={item.created_at}>
                                {formatDateTime(item.created_at)}
                              </time>
                            </p>
                            <span className="text-xs font-medium text-navy-700">
                              {isMarking
                                ? t('notifications.markingAsRead')
                                : t('notifications.clickToMarkRead')}
                            </span>
                          </div>
                        </button>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}

            {!loading && !error && hasMore && (
              <div className="px-5 py-4 border-t border-navy-100 bg-navy-50/30 flex justify-center">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleLoadMore}
                  disabled={loadingMore}
                >
                  {loadingMore ? t('notifications.loadingMore') : t('notifications.loadMore')}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
};
