/**
 * Strict TypeScript interfaces matching backend schemas in
 * `backend/app/schemas/notification.py`.
 *
 * Security note: `user_id` is never exposed by the backend or accepted by the frontend.
 */

export interface NotificationItem {
  id: string;
  issue_id: string | null;
  notification_type: string;
  title: string;
  body: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
  limit: number;
  offset: number;
}

export interface UnreadCountResponse {
  unread_count: number;
}

export interface MarkAllReadResponse {
  updated_count: number;
}
