import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  Bell,
  ClipboardList,
  Cpu,
  Database,
  GitBranch,
  Globe,
  History,
  LayoutDashboard,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { GovPortalNav } from '../components/GovPortalNav';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Badge } from '../components/Badge';
import { Button } from '../components/Button';
import { ErrorBanner, LoadingState } from '../components/FeedbackStates';
import { useAuth } from '../features/auth/AuthContext';
import { apiRequest } from '../services/api';
import { fetchAdminAuditLogs, fetchAdminJurisdictions } from '../services/adminService';
import type { AuditLogEntry, JurisdictionRule } from '../types/admin';
import { isPlatformAdminOnly } from '../types/issueStatus';
import { formatDateTime } from '../utils/issueDisplay';

interface AdminOverviewResponse {
  message: string;
  role_count: number;
  department_count: number;
  region_count: number;
  routing_rule_count: number;
  database_backend: string;
  postgis_status: string;
  roles: Array<{
    code: string;
    name_en: string;
    is_government_role: boolean;
  }>;
}

const AUDIT_PAGE_SIZE = 15;
const RULE_PAGE_SIZE = 20;

export const AdminDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const canViewAuditLogs = Boolean(user?.permissions.includes('audit:view_scoped'));
  const canViewAnalytics = Boolean(user?.permissions.includes('analytics:view_scoped'));
  const platformOnlyRedacted = isPlatformAdminOnly(user?.role_codes ?? []);

  const [data, setData] = useState<AdminOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Audit logs state
  const [auditItems, setAuditItems] = useState<AuditLogEntry[]>([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditPage, setAuditPage] = useState(1);
  const [auditTotalPages, setAuditTotalPages] = useState(0);
  const [auditAction, setAuditAction] = useState('');
  const [auditEntityType, setAuditEntityType] = useState('');
  const [auditEntityId, setAuditEntityId] = useState('');
  const [auditDateFrom, setAuditDateFrom] = useState('');
  const [auditDateTo, setAuditDateTo] = useState('');
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);

  // Jurisdiction rules state (read-only)
  const [rules, setRules] = useState<JurisdictionRule[]>([]);
  const [ruleTotal, setRuleTotal] = useState(0);
  const [rulePage, setRulePage] = useState(1);
  const [ruleTotalPages, setRuleTotalPages] = useState(0);
  const [ruleActiveFilter, setRuleActiveFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [ruleLoading, setRuleLoading] = useState(false);
  const [ruleError, setRuleError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<AdminOverviewResponse>('/admin/overview')
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Unable to load admin overview.');
      })
      .finally(() => setLoading(false));
  }, []);

  const loadAuditLogs = useCallback(async () => {
    if (!canViewAuditLogs) return;
    setAuditLoading(true);
    setAuditError(null);
    try {
      const res = await fetchAdminAuditLogs({
        page: auditPage,
        page_size: AUDIT_PAGE_SIZE,
        action: auditAction || undefined,
        entity_type: auditEntityType || undefined,
        entity_id: auditEntityId || undefined,
        date_from: auditDateFrom ? new Date(auditDateFrom).toISOString() : undefined,
        date_to: auditDateTo ? new Date(auditDateTo).toISOString() : undefined,
      });
      setAuditItems(res.items);
      setAuditTotal(res.total);
      setAuditTotalPages(res.total_pages);
    } catch (err: unknown) {
      setAuditError(err instanceof Error ? err.message : 'Unable to load audit logs.');
    } finally {
      setAuditLoading(false);
    }
  }, [
    auditAction,
    auditDateFrom,
    auditDateTo,
    auditEntityId,
    auditEntityType,
    auditPage,
    canViewAuditLogs,
  ]);

  const loadJurisdictions = useCallback(async () => {
    setRuleLoading(true);
    setRuleError(null);
    try {
      const isActiveParam =
        ruleActiveFilter === 'all' ? null : ruleActiveFilter === 'active';
      const res = await fetchAdminJurisdictions({
        page: rulePage,
        page_size: RULE_PAGE_SIZE,
        is_active: isActiveParam,
      });
      setRules(res.items);
      setRuleTotal(res.total);
      setRuleTotalPages(res.total_pages);
    } catch (err: unknown) {
      setRuleError(err instanceof Error ? err.message : 'Unable to load jurisdiction rules.');
    } finally {
      setRuleLoading(false);
    }
  }, [ruleActiveFilter, rulePage]);

  useEffect(() => {
    void loadAuditLogs();
  }, [loadAuditLogs]);

  useEffect(() => {
    void loadJurisdictions();
  }, [loadJurisdictions]);

  return (
    <DashboardLayout
      title="Administration Console"
      subtitle="District, state, central, and platform oversight of JanaSetu hierarchy, RBAC roles, audit logs, and read-only routing rules."
      portalLabel="Admin Console (Simulated)"
      portalTone="teal"
    >
      <GovPortalNav />

      <div className="mb-4 rounded-lg border border-saffron-200 bg-saffron-50/70 px-4 py-2 text-xs font-medium text-saffron-900">
        Simulated demonstration data — Coimbatore, Tamil Nadu pilot. Relational audit logs are
        timestamped database records (not blockchain).
      </div>

      {loading && <LoadingState label="Loading administrative console..." />}
      {error && <ErrorBanner title="Access or API error" message={error} />}

      {data && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Canonical Roles</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">{data.role_count}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Departments (Sim.)</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">{data.department_count}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Regions</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">{data.region_count}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <p className="text-xs text-navy-500 font-medium">Routing Rules</p>
                <p className="text-3xl font-bold text-navy-900 mt-1">{data.routing_rule_count}</p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900">
                Implemented Oversight Modules
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Quick access to implemented portals authorized by your active backend role.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {[
                  {
                    to: '/gov',
                    title: 'Government Operations',
                    desc: platformOnlyRedacted
                      ? 'Aggregate operational counts (redacted for platform_admin).'
                      : 'Scoped operational dashboard and queue summary.',
                    badge: platformOnlyRedacted ? 'Redacted View' : 'Scoped Access',
                    icon: LayoutDashboard,
                    show: true,
                  },
                  {
                    to: '/gov/queue',
                    title: 'Civic Issue Monitoring',
                    desc: platformOnlyRedacted
                      ? 'Monitor civic issues without citizen contact details or exact addresses.'
                      : 'Review and triage issues within your assigned scope.',
                    badge: platformOnlyRedacted ? 'Redacted' : 'Operational',
                    icon: ClipboardList,
                    show: true,
                  },
                  {
                    to: '/gov/analytics',
                    title: 'Operational Analytics',
                    desc: 'Department workload, resolution trends, and SLA breakdown charts.',
                    badge: 'Analytics',
                    icon: BarChart3,
                    show: canViewAnalytics,
                  },
                  {
                    to: '/gov/intelligence',
                    title: 'Civic Intelligence',
                    desc: 'Hotspot clusters, aging issues, and priority distribution insights.',
                    badge: 'Intelligence',
                    icon: Cpu,
                    show: canViewAnalytics,
                  },
                  {
                    to: '/transparency',
                    title: 'Public Transparency',
                    desc: 'Anonymised public stats, map, issued records, and pilot projects.',
                    badge: 'Public Safe',
                    icon: Globe,
                    show: true,
                  },
                  {
                    to: '/notifications',
                    title: 'Notifications Centre',
                    desc: 'In-app event alerts, unread counters, and read-state management.',
                    badge: 'Authenticated',
                    icon: Bell,
                    show: true,
                  },
                ]
                  .filter((item) => item.show)
                  .map(({ to, title, desc, badge, icon: Icon }) => (
                    <Link
                      key={to}
                      to={to}
                      className="group rounded-lg border border-navy-100 bg-navy-50/30 p-3.5 hover:border-civicteal-300 hover:bg-civicteal-50/30 transition-colors flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2 mb-1.5">
                          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-navy-900 group-hover:text-civicteal-800">
                            <Icon className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                            {title}
                          </span>
                          <Badge tone="slate">{badge}</Badge>
                        </div>
                        <p className="text-[11px] text-navy-600 leading-relaxed">{desc}</p>
                      </div>
                      <span className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-semibold text-civicteal-700">
                        Open module
                        <ArrowRight className="w-3 h-3" aria-hidden="true" />
                      </span>
                    </Link>
                  ))}
              </div>
              <p className="text-[11px] text-navy-500 border-t border-navy-100 pt-3">
                <strong>Scope &amp; privacy note:</strong> RBAC role definitions, departments, and
                jurisdiction routing rules below are <strong>read-only</strong> in this prototype
                (no mutation APIs).{' '}
                {platformOnlyRedacted &&
                  'For platform_admin-only accounts, private evidence photos and citizen dispute details are intentionally restricted by backend privacy policy (handled by operational roles such as district_admin and dept_supervisor).'}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Database className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                Database &amp; Geospatial Readiness
              </h2>
            </CardHeader>
            <CardContent className="text-sm text-navy-700 flex flex-wrap gap-3 items-center">
              <Badge tone="navy">Engine: {data.database_backend}</Badge>
              <Badge tone="saffron">PostGIS: {data.postgis_status}</Badge>
              <Badge tone="teal">
                <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                Authorized via /api/v1/admin/overview
              </Badge>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                <Users className="w-4 h-4 text-navy-700" aria-hidden="true" />
                Registered RBAC Role Definitions
              </h2>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-navy-50 text-navy-700 text-xs uppercase tracking-wider">
                  <tr>
                    <th className="px-5 py-3">Role Code</th>
                    <th className="px-5 py-3">Display Name</th>
                    <th className="px-5 py-3">Category</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-100">
                  {data.roles.map((r) => (
                    <tr key={r.code}>
                      <td className="px-5 py-3 font-mono text-xs text-navy-800">{r.code}</td>
                      <td className="px-5 py-3 font-medium text-navy-900">{r.name_en}</td>
                      <td className="px-5 py-3">
                        <Badge tone={r.is_government_role ? 'saffron' : 'slate'}>
                          {r.is_government_role ? 'Simulated Gov Role' : 'Public / Citizen / Platform'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* A. Read-Only Scoped Audit Log Viewer */}
          {canViewAuditLogs && (
            <Card>
              <CardHeader className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                    <History className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                    Audit Log Viewer ({auditTotal})
                  </h2>
                  <p className="text-xs text-navy-500 mt-0.5">
                    Read-only, newest-first, scoped by backend RBAC with sensitive metadata redacted.
                  </p>
                </div>
                <Button variant="outline" size="sm" onClick={() => void loadAuditLogs()}>
                  <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                  Refresh
                </Button>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 text-xs">
                  <input
                    type="text"
                    placeholder="Action (e.g. issue.created)"
                    aria-label="Filter by action"
                    value={auditAction}
                    onChange={(e) => {
                      setAuditAction(e.target.value);
                      setAuditPage(1);
                    }}
                    className="rounded-lg border border-navy-200 px-2.5 py-1.5 bg-white"
                  />
                  <input
                    type="text"
                    placeholder="Entity type (e.g. disputes)"
                    aria-label="Filter by entity type"
                    value={auditEntityType}
                    onChange={(e) => {
                      setAuditEntityType(e.target.value);
                      setAuditPage(1);
                    }}
                    className="rounded-lg border border-navy-200 px-2.5 py-1.5 bg-white"
                  />
                  <input
                    type="text"
                    placeholder="Entity UUID (optional)"
                    aria-label="Filter by entity ID"
                    value={auditEntityId}
                    onChange={(e) => {
                      setAuditEntityId(e.target.value);
                      setAuditPage(1);
                    }}
                    className="rounded-lg border border-navy-200 px-2.5 py-1.5 bg-white font-mono"
                  />
                  <input
                    type="datetime-local"
                    aria-label="Date from"
                    value={auditDateFrom}
                    onChange={(e) => {
                      setAuditDateFrom(e.target.value);
                      setAuditPage(1);
                    }}
                    className="rounded-lg border border-navy-200 px-2.5 py-1.5 bg-white"
                  />
                  <input
                    type="datetime-local"
                    aria-label="Date to"
                    value={auditDateTo}
                    onChange={(e) => {
                      setAuditDateTo(e.target.value);
                      setAuditPage(1);
                    }}
                    className="rounded-lg border border-navy-200 px-2.5 py-1.5 bg-white"
                  />
                </div>

                {auditLoading && <LoadingState label="Loading scoped audit logs..." />}
                {!auditLoading && auditError && (
                  <ErrorBanner title="Audit logs unavailable" message={auditError} />
                )}
                {!auditLoading && !auditError && auditItems.length === 0 && (
                  <p className="text-xs text-navy-500 text-center py-6">
                    No audit records match the current scope and filters.
                  </p>
                )}
                {!auditLoading && !auditError && auditItems.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-navy-50 text-navy-700 uppercase tracking-wider">
                        <tr>
                          <th className="px-3 py-2.5">Timestamp</th>
                          <th className="px-3 py-2.5">Action</th>
                          <th className="px-3 py-2.5">Role</th>
                          <th className="px-3 py-2.5">Entity</th>
                          <th className="px-3 py-2.5">Scope</th>
                          <th className="px-3 py-2.5">Redacted Summary</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-navy-100">
                        {auditItems.map((log) => (
                          <tr key={log.id} className="align-top hover:bg-navy-50/40">
                            <td className="px-3 py-2.5 whitespace-nowrap text-navy-600">
                              {formatDateTime(log.created_at)}
                            </td>
                            <td className="px-3 py-2.5 font-mono font-semibold text-navy-900">
                              {log.action}
                            </td>
                            <td className="px-3 py-2.5">
                              <Badge tone="slate">{log.actor_role || 'system'}</Badge>
                            </td>
                            <td className="px-3 py-2.5">
                              <span className="font-medium text-navy-800">{log.entity_type}</span>
                              {log.entity_id && (
                                <span className="block font-mono text-[10px] text-navy-500">
                                  {log.entity_id.slice(0, 8)}…
                                </span>
                              )}
                            </td>
                            <td className="px-3 py-2.5 text-navy-600">
                              {log.department_name || log.region_name || 'Global'}
                            </td>
                            <td className="px-3 py-2.5 max-w-xs">
                              <pre className="text-[10px] bg-navy-50 rounded p-1.5 overflow-x-auto text-navy-700">
                                {JSON.stringify(log.summary)}
                              </pre>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {auditTotalPages > 1 && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-navy-100 text-xs">
                    <span className="text-navy-500">
                      Page {auditPage} of {auditTotalPages} ({auditTotal} records, size{' '}
                      {AUDIT_PAGE_SIZE})
                    </span>
                    <div className="flex gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={auditPage <= 1}
                        onClick={() => setAuditPage((p) => Math.max(1, p - 1))}
                      >
                        Previous
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={auditPage >= auditTotalPages}
                        onClick={() => setAuditPage((p) => p + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* B. Read-Only Jurisdiction Routing Rules */}
          <Card>
            <CardHeader className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <GitBranch className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                  Jurisdiction Routing Rules ({ruleTotal})
                </h2>
                <Badge tone="slate">Read-Only</Badge>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <select
                  aria-label="Filter routing rules by status"
                  value={ruleActiveFilter}
                  onChange={(e) => {
                    setRuleActiveFilter(e.target.value as 'all' | 'active' | 'inactive');
                    setRulePage(1);
                  }}
                  className="rounded-lg border border-navy-200 bg-white px-2.5 py-1.5"
                >
                  <option value="all">All Rules</option>
                  <option value="active">Active Only</option>
                  <option value="inactive">Inactive Only</option>
                </select>
                <Button variant="outline" size="sm" onClick={() => void loadJurisdictions()}>
                  <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                  Refresh
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {ruleLoading && <LoadingState label="Loading jurisdiction rules..." />}
              {!ruleLoading && ruleError && (
                <ErrorBanner title="Jurisdictions unavailable" message={ruleError} />
              )}
              {!ruleLoading && !ruleError && rules.length === 0 && (
                <p className="text-xs text-navy-500 text-center py-6">
                  No jurisdiction routing rules match the selected filter.
                </p>
              )}
              {!ruleLoading && !ruleError && rules.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-navy-50 text-navy-700 uppercase tracking-wider">
                      <tr>
                        <th className="px-4 py-2.5">Department</th>
                        <th className="px-4 py-2.5">Category</th>
                        <th className="px-4 py-2.5">Region</th>
                        <th className="px-4 py-2.5">Asset Class</th>
                        <th className="px-4 py-2.5 text-right">Priority</th>
                        <th className="px-4 py-2.5">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-navy-100">
                      {rules.map((rule) => (
                        <tr key={rule.id} className="hover:bg-navy-50/40">
                          <td className="px-4 py-2.5 font-medium text-navy-900">
                            {rule.department_name}
                            <span className="block font-mono text-[10px] text-navy-500">
                              {rule.department_code}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-navy-800">{rule.category_name}</td>
                          <td className="px-4 py-2.5 text-navy-700">{rule.region_name}</td>
                          <td className="px-4 py-2.5 font-mono text-navy-700">
                            {rule.asset_class || 'wildcard (*)'}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold text-navy-900">
                            {rule.match_priority}
                          </td>
                          <td className="px-4 py-2.5">
                            <Badge tone={rule.is_active ? 'teal' : 'slate'}>
                              {rule.is_active ? 'Active' : 'Inactive'}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {ruleTotalPages > 1 && (
                <div className="flex items-center justify-between pt-3 border-t border-navy-100 text-xs">
                  <span className="text-navy-500">
                    Page {rulePage} of {ruleTotalPages} ({ruleTotal} rules)
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={rulePage <= 1}
                      onClick={() => setRulePage((p) => Math.max(1, p - 1))}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={rulePage >= ruleTotalPages}
                      onClick={() => setRulePage((p) => p + 1)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </DashboardLayout>
  );
};
