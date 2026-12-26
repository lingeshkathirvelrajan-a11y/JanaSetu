import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useAuth } from '../auth/AuthContext';
import { getUnreadNotificationCount } from '../../services/notificationService';

interface NotificationContextValue {
  unreadCount: number;
  unreadLoaded: boolean;
  loadingUnread: boolean;
  refreshUnreadCount: () => Promise<number | null>;
  syncUnreadCount: (count: number) => void;
}

const NotificationContext = createContext<NotificationContextValue | null>(null);

export const NotificationProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, user } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);
  const [unreadLoaded, setUnreadLoaded] = useState(false);
  const [loadingUnread, setLoadingUnread] = useState(false);

  const mountedRef = useRef(true);
  const inFlightRef = useRef<Promise<number | null> | null>(null);
  const activeUserId = isAuthenticated && user ? user.id : null;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const syncUnreadCount = useCallback((count: number) => {
    const safeCount = Number.isFinite(count) && count > 0 ? Math.floor(count) : 0;
    setUnreadCount(safeCount);
    setUnreadLoaded(true);
  }, []);

  const refreshUnreadCount = useCallback(async (): Promise<number | null> => {
    if (!activeUserId) {
      if (mountedRef.current) {
        setUnreadCount(0);
        setUnreadLoaded(false);
      }
      return 0;
    }

    if (inFlightRef.current) {
      return inFlightRef.current;
    }

    if (mountedRef.current) {
      setLoadingUnread(true);
    }

    const request = (async () => {
      try {
        const res = await getUnreadNotificationCount();
        const safeCount =
          Number.isFinite(res.unread_count) && res.unread_count > 0
            ? Math.floor(res.unread_count)
            : 0;
        if (mountedRef.current) {
          setUnreadCount(safeCount);
          setUnreadLoaded(true);
        }
        return safeCount;
      } catch {
        // Non-fatal for header badge; NotificationsPage surfaces explicit errors.
        return null;
      } finally {
        inFlightRef.current = null;
        if (mountedRef.current) {
          setLoadingUnread(false);
        }
      }
    })();

    inFlightRef.current = request;
    return request;
  }, [activeUserId]);

  useEffect(() => {
    if (!activeUserId) {
      setUnreadCount(0);
      setUnreadLoaded(false);
      setLoadingUnread(false);
      return;
    }
    void refreshUnreadCount();
  }, [activeUserId, refreshUnreadCount]);

  return (
    <NotificationContext.Provider
      value={{
        unreadCount,
        unreadLoaded,
        loadingUnread,
        refreshUnreadCount,
        syncUnreadCount,
      }}
    >
      {children}
    </NotificationContext.Provider>
  );
};

export function useNotifications(): NotificationContextValue {
  const ctx = useContext(NotificationContext);
  if (!ctx) {
    throw new Error('useNotifications must be used inside <NotificationProvider>.');
  }
  return ctx;
}
