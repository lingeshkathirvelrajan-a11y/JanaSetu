import React from 'react';
import { NavLink } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { useNotifications } from '../features/notifications/NotificationContext';
import { useLanguage } from '../contexts/LanguageContext';
import { cn } from '../utils/cn';

interface NotificationBellProps {
  compact?: boolean;
}

export const NotificationBell: React.FC<NotificationBellProps> = ({ compact = false }) => {
  const { unreadCount } = useNotifications();
  const { t } = useLanguage();
  const displayCount = unreadCount > 99 ? '99+' : String(unreadCount);
  const ariaLabel =
    unreadCount > 0
      ? t('notifications.bellLabelUnread', { count: unreadCount })
      : t('notifications.bellLabel');

  return (
    <NavLink
      to="/notifications"
      aria-label={ariaLabel}
      title={ariaLabel}
      className={({ isActive }) =>
        cn(
          'relative inline-flex items-center justify-center rounded-lg transition-colors',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-500 focus-visible:ring-offset-2',
          compact ? 'p-2' : 'p-2',
          isActive
            ? 'bg-navy-100 text-navy-900'
            : 'text-navy-600 hover:text-navy-900 hover:bg-navy-50'
        )
      }
    >
      <Bell className="w-5 h-5" aria-hidden="true" />
      {unreadCount > 0 && (
        <span
          aria-hidden="true"
          className="absolute -top-0.5 -right-0.5 min-w-[1.125rem] h-[1.125rem] px-1 rounded-full bg-saffron-600 text-white text-[10px] font-bold leading-none flex items-center justify-center ring-2 ring-white"
        >
          {displayCount}
        </span>
      )}
    </NavLink>
  );
};
