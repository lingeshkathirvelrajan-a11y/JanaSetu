export type IssueStatus =
  | 'submitted'
  | 'under_review'
  | 'assigned'
  | 'in_progress'
  | 'pending_verification'
  | 'resolved'
  | 'closed'
  | 'disputed'
  | 'reopened'
  | 'duplicate'
  | 'rejected';

export const ALL_ISSUE_STATUSES: IssueStatus[] = [
  'submitted',
  'under_review',
  'assigned',
  'in_progress',
  'pending_verification',
  'resolved',
  'closed',
  'disputed',
  'reopened',
  'duplicate',
  'rejected',
];

const OPERATIONAL_GOV_ROLES = new Set([
  'dept_operator',
  'dept_supervisor',
  'district_admin',
  'state_admin',
  'central_admin',
]);

const SUPERVISOR_ADMIN_ROLES = new Set([
  'dept_supervisor',
  'district_admin',
  'state_admin',
  'central_admin',
]);

export function isPlatformAdminOnly(roleCodes: string[]): boolean {
  return (
    roleCodes.includes('platform_admin') &&
    !roleCodes.some((code) => OPERATIONAL_GOV_ROLES.has(code))
  );
}

export function isSupervisorOrAdmin(roleCodes: string[]): boolean {
  return roleCodes.some((code) => SUPERVISOR_ADMIN_ROLES.has(code));
}

export function isOperatorOnly(roleCodes: string[]): boolean {
  return (
    roleCodes.includes('dept_operator') &&
    !roleCodes.some((code) => SUPERVISOR_ADMIN_ROLES.has(code))
  );
}

/**
 * Mirrors backend `issue_state_service.ALLOWED_TRANSITIONS` for UX display only.
 * The FastAPI backend remains the sole authority for validating transitions.
 */
export function getPermittedNextStatuses(
  currentStatus: IssueStatus,
  roleCodes: string[],
  permissions: string[],
  isAssignedToCurrentUser: boolean
): IssueStatus[] {
  if (!permissions.includes('issue:update_status')) return [];
  const isSupOrAdmin = isSupervisorOrAdmin(roleCodes);
  const isOpOnly = isOperatorOnly(roleCodes);
  if (!isSupOrAdmin && !isOpOnly) return [];

  const supMap: Record<IssueStatus, IssueStatus[]> = {
    submitted: ['under_review', 'assigned', 'duplicate', 'rejected'],
    under_review: ['assigned', 'duplicate', 'rejected'],
    assigned: ['in_progress', 'under_review'],
    in_progress: ['pending_verification', 'assigned'],
    pending_verification: ['resolved', 'in_progress', 'disputed'],
    resolved: ['closed', 'disputed'],
    disputed: ['reopened', 'closed'],
    reopened: ['assigned', 'in_progress'],
    closed: [],
    duplicate: [],
    rejected: [],
  };

  if (isSupOrAdmin) {
    return supMap[currentStatus].filter((next) => {
      if (next === 'resolved' && !permissions.includes('verification:approve')) return false;
      if (next === 'reopened' && !permissions.includes('issue:reopen')) return false;
      return true;
    });
  }

  // Operator-only: only on assigned/in_progress issues assigned specifically to them
  if (!isAssignedToCurrentUser) return [];
  if (currentStatus === 'assigned') return ['in_progress', 'under_review'];
  if (currentStatus === 'in_progress') return ['pending_verification', 'assigned'];
  return [];
}

export function statusRequiresNote(fromStatus: IssueStatus, toStatus: IssueStatus): boolean {
  if (toStatus === 'duplicate' || toStatus === 'rejected') return true;
  if (fromStatus === 'disputed' && (toStatus === 'reopened' || toStatus === 'closed')) return true;
  return false;
}
