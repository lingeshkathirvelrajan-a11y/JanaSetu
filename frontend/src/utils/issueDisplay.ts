import type { ComponentProps } from 'react';
import type { Badge } from '../components/Badge';
import { ASSET_CLASS_OPTIONS } from '../types/issue';

type BadgeTone = NonNullable<ComponentProps<typeof Badge>['tone']>;

export interface DisplayMeta {
  label: string;
  tone: BadgeTone;
}

const STATUS_MAP: Record<string, DisplayMeta> = {
  submitted: { label: 'Submitted', tone: 'blue' },
  under_review: { label: 'Under Review', tone: 'navy' },
  assigned: { label: 'Assigned', tone: 'navy' },
  in_progress: { label: 'In Progress', tone: 'saffron' },
  pending_verification: { label: 'Pending Verification', tone: 'saffron' },
  resolved: { label: 'Resolved', tone: 'teal' },
  closed: { label: 'Closed', tone: 'teal' },
  disputed: { label: 'Disputed', tone: 'red' },
  reopened: { label: 'Reopened', tone: 'red' },
  duplicate: { label: 'Duplicate', tone: 'slate' },
  rejected: { label: 'Rejected', tone: 'slate' },
};

const PRIORITY_MAP: Record<string, DisplayMeta> = {
  low: { label: 'Low', tone: 'slate' },
  medium: { label: 'Medium', tone: 'blue' },
  high: { label: 'High', tone: 'saffron' },
  critical: { label: 'Critical', tone: 'red' },
};

const LOCATION_SOURCE_MAP: Record<string, string> = {
  map_pin: 'Map pin',
  browser_gps: 'Browser GPS',
  manual: 'Manual coordinates',
};

export const OPEN_ISSUE_STATUSES = new Set([
  'submitted',
  'under_review',
  'assigned',
  'in_progress',
  'pending_verification',
  'disputed',
  'reopened',
]);

export const RESOLVED_ISSUE_STATUSES = new Set(['resolved', 'closed']);

function humanizeCode(code: string): string {
  return code
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function getStatusDisplay(status: string): DisplayMeta {
  return STATUS_MAP[status] || { label: humanizeCode(status), tone: 'slate' };
}

export function getPriorityDisplay(level: string): DisplayMeta {
  return PRIORITY_MAP[level] || { label: humanizeCode(level), tone: 'slate' };
}

export function formatShortDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date);
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function getAssetClassLabel(value: string | null): string {
  if (!value || value === 'unknown') return 'Not specified';
  const match = ASSET_CLASS_OPTIONS.find((opt) => opt.value === value);
  return match ? match.label : humanizeCode(value);
}

export function getLocationSourceLabel(source: string): string {
  return LOCATION_SOURCE_MAP[source] || humanizeCode(source);
}
