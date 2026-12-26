import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  FilterX,
  RefreshCw,
  Search,
} from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { GovPortalNav } from '../../components/GovPortalNav';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { useAuth } from '../../features/auth/AuthContext';
import { fetchCategories, fetchRegions } from '../../services/taxonomyService';
import { listGovDepartments, listGovIssues } from '../../services/govService';
import type { AdministrativeRegion, IssueCategory } from '../../types/taxonomy';
import type {
  GovDepartmentOption,
  GovIssueSummary,
  IssueStatus,
  PriorityLevel,
} from '../../types/gov';
import { ALL_ISSUE_STATUSES, isPlatformAdminOnly } from '../../types/issueStatus';
import {
  formatShortDate,
  getPriorityDisplay,
  getStatusDisplay,
} from '../../utils/issueDisplay';

const PAGE_SIZE = 15;
const REGIONAL_OR_NATIONAL = new Set(['district_admin', 'state_admin', 'central_admin']);

export const GovQueuePage: React.FC = () => {
  const { user } = useAuth();
  const roleCodes = user?.role_codes ?? [];
  const isRedactedAdmin = isPlatformAdminOnly(roleCodes);
  const canFilterDepartments =
    Boolean(user?.permissions.includes('issue:assign')) && !isRedactedAdmin;
  const canFilterRegions =
    roleCodes.some((r) => REGIONAL_OR_NATIONAL.has(r)) || isRedactedAdmin;

  // Taxonomy / lookup options
  const [categories, setCategories] = useState<IssueCategory[]>([]);
  const [regions, setRegions] = useState<AdministrativeRegion[]>([]);
  const [departments, setDepartments] = useState<GovDepartmentOption[]>([]);

  // Filters
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<IssueStatus | ''>('');
  const [priorityFilter, setPriorityFilter] = useState<PriorityLevel | ''>('');
  const [categoryId, setCategoryId] = useState('');
  const [regionId, setRegionId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [assignedToMe, setAssignedToMe] = useState(false);
  const [unassignedOnly, setUnassignedOnly] = useState(false);

  // Results
  const [items, setItems] = useState<GovIssueSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      fetchCategories().then((r) => setCategories(r.items)).catch(() => {}),
      canFilterRegions ? fetchRegions().then((r) => setRegions(r.items)).catch(() => {}) : Promise.resolve(),
      canFilterDepartments ? listGovDepartments().then(setDepartments).catch(() => {}) : Promise.resolve(),
    ]);
  }, [canFilterDepartments, canFilterRegions]);

  const loadQueue = useCallback(
    async (nextOffset: number) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listGovIssues({
          status: statusFilter,
          priority: priorityFilter,
          category_id: categoryId || undefined,
          region_id: regionId || undefined,
          department_id: departmentId || undefined,
          assigned_to_me: assignedToMe,
          unassigned: unassignedOnly,
          search: appliedSearch || undefined,
          limit: PAGE_SIZE,
          offset: nextOffset,
        });
        setItems(res.items);
        setTotal(res.total);
        setOffset(res.offset);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : 'Unable to load government issue queue.');
      } finally {
        setLoading(false);
      }
    },
    [
      appliedSearch,
      assignedToMe,
      categoryId,
      departmentId,
      priorityFilter,
      regionId,
      statusFilter,
      unassignedOnly,
    ]
  );

  useEffect(() => {
    void loadQueue(0);
  }, [loadQueue]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setAppliedSearch(searchInput.trim());
  };

  const clearFilters = () => {
    setSearchInput('');
    setAppliedSearch('');
    setStatusFilter('');
    setPriorityFilter('');
    setCategoryId('');
    setRegionId('');
    setDepartmentId('');
    setAssignedToMe(false);
    setUnassignedOnly(false);
  };

  const hasPrev = offset > 0;
  const hasNext = offset + items.length < total;
  const showingFrom = total === 0 ? 0 : offset + 1;
  const showingTo = offset + items.length;

  return (
    <DashboardLayout
      title="Department Issue Queue"
      subtitle="Search, filter, and open civic reports within your backend-authorized department or regional scope."
      portalLabel="Gov Ops (Simulated)"
      portalTone="saffron"
    >
      <GovPortalNav />

      <div className="space-y-5">
        {/* Filter Bar */}
        <Card>
          <CardContent className="space-y-3">
            <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row gap-2.5">
              <div className="relative flex-1">
                <Search
                  className="w-4 h-4 text-navy-400 absolute left-3 top-1/2 -translate-y-1/2"
                  aria-hidden="true"
                />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search by reference code (JS-CBE-...) or issue title"
                  className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-navy-200 text-navy-900 placeholder:text-navy-400 focus:outline-none focus:ring-2 focus:ring-civicteal-500/40"
                />
              </div>
              <Button type="submit" variant="primary" size="sm">
                Search
              </Button>
              <Button type="button" variant="outline" size="sm" onClick={clearFilters}>
                <FilterX className="w-3.5 h-3.5" aria-hidden="true" />
                Clear
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void loadQueue(offset)}
              >
                <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                Refresh
              </Button>
            </form>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as IssueStatus | '')}
                className="rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs text-navy-900 bg-white"
              >
                <option value="">All Statuses</option>
                {ALL_ISSUE_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {getStatusDisplay(st).label}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by priority"
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value as PriorityLevel | '')}
                className="rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs text-navy-900 bg-white"
              >
                <option value="">All Priorities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>

              <select
                aria-label="Filter by category"
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                className="rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs text-navy-900 bg-white"
              >
                <option value="">All Categories</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name_en}
                  </option>
                ))}
              </select>

              {canFilterDepartments && (
                <select
                  aria-label="Filter by department"
                  value={departmentId}
                  onChange={(e) => setDepartmentId(e.target.value)}
                  className="rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs text-navy-900 bg-white"
                >
                  <option value="">All Authorized Departments</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name_en}
                    </option>
                  ))}
                </select>
              )}

              {canFilterRegions && (
                <select
                  aria-label="Filter by region"
                  value={regionId}
                  onChange={(e) => setRegionId(e.target.value)}
                  className="rounded-lg border border-navy-200 px-2.5 py-1.5 text-xs text-navy-900 bg-white"
                >
                  <option value="">All Authorized Regions</option>
                  {regions.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name_en} ({r.region_type})
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-navy-700 pt-1">
              {!isRedactedAdmin && (
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={assignedToMe}
                    onChange={(e) => setAssignedToMe(e.target.checked)}
                    className="rounded border-navy-300 text-civicteal-600 focus:ring-civicteal-500"
                  />
                  Assigned to me
                </label>
              )}
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={unassignedOnly}
                  onChange={(e) => setUnassignedOnly(e.target.checked)}
                  className="rounded border-navy-300 text-civicteal-600 focus:ring-civicteal-500"
                />
                Unassigned / Manual Triage only
              </label>
            </div>
          </CardContent>
        </Card>

        {/* Queue Table / Cards */}
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
              <ClipboardList className="w-4 h-4 text-saffron-600" aria-hidden="true" />
              Scoped Issues ({total})
            </h2>
            <span className="text-xs text-navy-500">
              {total > 0 ? `Showing ${showingFrom}–${showingTo} of ${total}` : 'Sorted by priority'}
            </span>
          </CardHeader>

          <CardContent className="p-0">
            {loading && <LoadingState label="Loading authorized issue queue..." />}

            {!loading && error && (
              <div className="p-5 space-y-3">
                <ErrorBanner title="Could not load issue queue" message={error} />
                <Button variant="outline" size="sm" onClick={() => void loadQueue(offset)}>
                  Try Again
                </Button>
              </div>
            )}

            {!loading && !error && items.length === 0 && (
              <div className="px-6 py-12 text-center space-y-2">
                <p className="text-sm font-semibold text-navy-900">
                  No matching issues found in your scope
                </p>
                <p className="text-xs text-navy-500">
                  Try clearing filters or broadening your search query.
                </p>
              </div>
            )}

            {!loading && !error && items.length > 0 && (
              <>
                <div className="hidden lg:block overflow-x-auto">
                  <table className="w-full text-sm text-left border-collapse">
                    <thead className="bg-navy-50/70 text-[11px] uppercase tracking-wide text-navy-600 border-b border-navy-100">
                      <tr>
                        <th className="py-3 px-4 font-semibold">Reference</th>
                        <th className="py-3 px-4 font-semibold">Issue</th>
                        <th className="py-3 px-4 font-semibold">Status</th>
                        <th className="py-3 px-4 font-semibold">Priority</th>
                        <th className="py-3 px-4 font-semibold">Department / Region</th>
                        {!isRedactedAdmin && (
                          <th className="py-3 px-4 font-semibold">Operator</th>
                        )}
                        <th className="py-3 px-4 font-semibold">Submitted</th>
                        <th className="py-3 px-4 font-semibold text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-navy-100">
                      {items.map((iss) => {
                        const st = getStatusDisplay(iss.status);
                        const pr = getPriorityDisplay(iss.priority_level);
                        return (
                          <tr key={iss.id} className="hover:bg-navy-50/40 transition-colors">
                            <td className="py-3 px-4 font-mono text-xs text-navy-700 whitespace-nowrap">
                              {iss.reference_code}
                            </td>
                            <td className="py-3 px-4 max-w-xs">
                              <p className="font-medium text-navy-900 truncate" title={iss.title}>
                                {iss.title}
                              </p>
                              <p className="text-xs text-navy-500 truncate">{iss.category_name}</p>
                            </td>
                            <td className="py-3 px-4 whitespace-nowrap">
                              <Badge tone={st.tone}>{st.label}</Badge>
                            </td>
                            <td className="py-3 px-4 whitespace-nowrap">
                              <Badge tone={pr.tone}>
                                {pr.label} ({Math.round(iss.priority_score)})
                              </Badge>
                            </td>
                            <td className="py-3 px-4 text-xs text-navy-700">
                              <p className="font-medium">
                                {iss.department_name || 'Manual Triage'}
                              </p>
                              <p className="text-navy-500">{iss.region_name}</p>
                            </td>
                            {!isRedactedAdmin && (
                              <td className="py-3 px-4 text-xs text-navy-700 whitespace-nowrap">
                                {iss.assigned_operator_name || 'Unassigned'}
                              </td>
                            )}
                            <td className="py-3 px-4 text-xs text-navy-600 whitespace-nowrap">
                              {formatShortDate(iss.submitted_at)}
                            </td>
                            <td className="py-3 px-4 text-right whitespace-nowrap">
                              <Link
                                to={`/gov/issues/${iss.id}`}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-civicteal-700 hover:underline"
                              >
                                Manage
                                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                              </Link>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {/* Mobile & tablet cards */}
                <div className="lg:hidden divide-y divide-navy-100">
                  {items.map((iss) => {
                    const st = getStatusDisplay(iss.status);
                    const pr = getPriorityDisplay(iss.priority_level);
                    return (
                      <div key={iss.id} className="p-4 space-y-2">
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="font-mono text-navy-600">{iss.reference_code}</span>
                          <span className="text-navy-500">{formatShortDate(iss.submitted_at)}</span>
                        </div>
                        <p className="text-sm font-semibold text-navy-900">{iss.title}</p>
                        <p className="text-xs text-navy-500">
                          {iss.category_name} • {iss.department_name || 'Manual Triage'} •{' '}
                          {iss.region_name}
                        </p>
                        {!isRedactedAdmin && (
                          <p className="text-xs text-navy-600">
                            Operator: {iss.assigned_operator_name || 'Unassigned'}
                          </p>
                        )}
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          <div className="flex flex-wrap gap-1.5">
                            <Badge tone={st.tone}>{st.label}</Badge>
                            <Badge tone={pr.tone}>
                              {pr.label} ({Math.round(iss.priority_score)})
                            </Badge>
                          </div>
                          <Link
                            to={`/gov/issues/${iss.id}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-civicteal-700 hover:underline"
                          >
                            Manage
                            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                          </Link>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {total > PAGE_SIZE && (
                  <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 border-t border-navy-100 bg-navy-50/40">
                    <p className="text-xs text-navy-600">
                      Page {Math.floor(offset / PAGE_SIZE) + 1} of {Math.ceil(total / PAGE_SIZE)}
                    </p>
                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={!hasPrev}
                        onClick={() => void loadQueue(Math.max(0, offset - PAGE_SIZE))}
                      >
                        <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                        Previous
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={!hasNext}
                        onClick={() => void loadQueue(offset + PAGE_SIZE)}
                      >
                        Next
                        <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  </div>
                )}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
};
