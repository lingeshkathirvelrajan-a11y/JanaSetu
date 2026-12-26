import { apiRequest } from './api';
import type {
  MarkAllReadResponse,
  NotificationItem,
  NotificationListResponse,
  UnreadCountResponse,
} from '../types/notification';

export interface ListNotificationsParams {
  limit?: number;
  offset?: number;
  unreadOnly?: boolean;
}

export async function listNotifications({
  limit = 20,
  offset = 0,
  unreadOnly = false,
}: ListNotificationsParams = {}): Promise<NotificationListResponse> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
    unread_only: String(unreadOnly),
  });
  return apiRequest<NotificationListResponse>(`/notifications?${params.toString()}`);
}

export async function getUnreadNotificationCount(): Promise<UnreadCountResponse> {
  return apiRequest<UnreadCountResponse>('/notifications/unread-count');
}

export async function markNotificationRead(notificationId: string): Promise<NotificationItem> {
  return apiRequest<NotificationItem>(
    `/notifications/${encodeURIComponent(notificationId)}/read`,
    { method: 'POST' }
  );
}

export async function markAllNotificationsRead(): Promise<MarkAllReadResponse> {
  return apiRequest<MarkAllReadResponse>('/notifications/read-all', {
    method: 'POST',
  });
}
