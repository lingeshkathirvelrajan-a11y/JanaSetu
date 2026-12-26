import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, RefreshCw, ShieldAlert } from 'lucide-react';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { TransparencyNav } from '../../components/TransparencyNav';
import { fetchPublicIssues } from '../../services/publicService';
import { fetchCategories, fetchDepartments, fetchRegions } from '../../services/taxonomyService';
import type { PublicIssueSummary } from '../../types/public';
import type { AdministrativeRegion, DepartmentSummary, IssueCategory } from '../../types/taxonomy';
import { formatDateTime, getPriorityDisplay, getStatusDisplay } from '../../utils/issueDisplay';

const PAGE_SIZE = 20;
const STATUS_OPTIONS = [
  'submitted',
  'under_review',
  'assigned',
  'in_progress',
  'pending_verification',
  'resolved',
  'closed',
  'disputed',
  'reopened',
];

export const PublicIssuesPage: React.FC = () => {
  const [categories, setCategories] = useState<IssueCategory[]>([]);
  const [regions, setRegions] = useState<AdministrativeRegion[]>([]);
  const [departments, setDepartments] = useState<DepartmentSummary[]>([]);

  const [categoryCode, setCategoryCode] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [regionCode, setRegionCode] = useState('');
  const [departmentCode, setDepartmentCode] = useState('');
  const [offset, setOffset] = useState(0);

  const [items, setItems] = useState<PublicIssueSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([fetchCategories(), fetchRegions(), fetchDepartments()])
      .then(([catRes, regRes, deptRes]) => {
        setCategories(catRes.items);
        setRegions(regRes.items);
        setDepartments(deptRes.items);
      })
      .catch(() => {});
  }, []);

  const loadIssues = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPublicIssues({
        category_code: categoryCode || undefined,
        status: statusFilter || undefined,
        region_code: regionCode || undefined,
        department_code: departmentCode || undefined,
        limit: PAGE_SIZE,
        offset,
      });
      setItems(res.items);
      setTotal(res.total);
      setNotice(res.data_notice);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load public issues.');
    } finally {
      setLoading(false);
    }
  }, [categoryCode, departmentCode, offset, regionCode, statusFilter]);

  useEffect(() => {
    void loadIssues();
  }, [loadIssues]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="pb-5">
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <Badge tone="teal">Public Issue Directory</Badge>
          <Badge tone="saffron">Simulated Coimbatore Pilot Data</Badge>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 tracking-tight">
          Public Civic Issue Summaries
        </h1>
        <p className="text-sm text-navy-600 mt-1 max-w-3xl">
          Anonymised status summaries with verification outcome and community rating aggregates.{' '}
          {notice}
        </p>
      </div>

      <TransparencyNav />

      <Card className="mb-6">
        <CardContent className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs items-end">
          <div>
            <label htmlFor="pub-iss-cat" className="block font-medium text-navy-700 mb-1">
              Category
            </label>
            <select
              id="pub-iss-cat"
              value={categoryCode}
              onChange={(e) => {
                setCategoryCode(e.target.value);
                setOffset(0);
              }}
              className="w-full rounded-lg border border-navy-200 bg-white px-2.5 py-2"
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.id} value={c.code}>
                  {c.name_en}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="pub-iss-status" className="block font-medium text-navy-700 mb-1">
              Status
            </label>
            <select
              id="pub-iss-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setOffset(0);
              }}
              className="w-full rounded-lg border border-navy-200 bg-white px-2.5 py-2"
            >
              <option value="">All Statuses</option>
              {STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  {getStatusDisplay(st).label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="pub-iss-region" className="block font-medium text-navy-700 mb-1">
              Region
            </label>
            <select
              id="pub-iss-region"
              value={regionCode}
              onChange={(e) => {
                setRegionCode(e.target.value);
                setOffset(0);
              }}
              className="w-full rounded-lg border border-navy-200 bg-white px-2.5 py-2"
            >
              <option value="">All Regions</option>
              {regions.map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name_en}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="pub-iss-dept" className="block font-medium text-navy-700 mb-1">
              Department
            </label>
            <select
              id="pub-iss-dept"
              value={departmentCode}
              onChange={(e) => {
                setDepartmentCode(e.target.value);
                setOffset(0);
              }}
              className="w-full rounded-lg border border-navy-200 bg-white px-2.5 py-2"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.code}>
                  {d.name_en}
                </option>
              ))}
            </select>
          </div>
          <Button variant="outline" size="sm" onClick={() => void loadIssues()}>
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            Refresh
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <h2 className="text-sm font-semibold text-navy-900">Public Issues ({total})</h2>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading && <LoadingState label="Loading public issues..." />}
          {!loading && error && <ErrorBanner title="Failed to load issues" message={error} />}
          {!loading && !error && items.length === 0 && (
            <p className="text-sm text-navy-500 text-center py-8">
              No public issues match the selected filters.
            </p>
          )}
          {!loading && !error && items.length > 0 && (
            <div className="space-y-3">
              {items.map((iss) => {
                const statusMeta = getStatusDisplay(iss.status);
                const prioMeta = getPriorityDisplay(iss.priority_level);
                return (
                  <div
                    key={iss.id}
                    className="rounded-lg border border-navy-100 p-4 flex flex-wrap items-start justify-between gap-3"
                  >
                    <div className="space-y-1.5 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-navy-50 text-navy-800 border border-navy-200">
                          {iss.reference_code}
                        </span>
                        <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                        <Badge tone={prioMeta.tone}>{prioMeta.label}</Badge>
                        {iss.safety_hazard_flag && (
                          <Badge tone="red">
                            <ShieldAlert className="w-3 h-3" aria-hidden="true" />
                            Safety Hazard
                          </Badge>
                        )}
                        {iss.verification_outcome && (
                          <Badge tone={iss.verification_outcome === 'approved' ? 'teal' : 'saffron'}>
                            Verification: {iss.verification_outcome.replace(/_/g, ' ')}
                          </Badge>
                        )}
                      </div>
                      <p className="text-sm font-semibold text-navy-900">{iss.category_name}</p>
                      <p className="text-xs text-navy-600">
                        {iss.region_name} • {iss.department_name || 'Manual District Triage'} •
                        Approx ({iss.public_lat.toFixed(3)}, {iss.public_lng.toFixed(3)})
                      </p>
                      <p className="text-[11px] text-navy-500">
                        Submitted {formatDateTime(iss.submitted_at)}
                        {iss.resolved_at ? ` • Resolved ${formatDateTime(iss.resolved_at)}` : ''}
                        {iss.community_feedback.total_count > 0
                          ? ` • Community: ${iss.community_feedback.total_count} rating${
                              iss.community_feedback.total_count === 1 ? '' : 's'
                            }${
                              iss.community_feedback.average_rating !== null
                                ? ` (avg ${iss.community_feedback.average_rating.toFixed(1)}/5)`
                                : ''
                            }`
                          : ''}
                      </p>
                    </div>
                    <Link to={`/transparency/issues/${iss.id}`}>
                      <Button variant="outline" size="sm">
                        View Summary
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Button>
                    </Link>
                  </div>
                );
              })}
            </div>
          )}

          {!loading && !error && total > PAGE_SIZE && (
            <div className="flex items-center justify-between pt-3 border-t border-navy-100 text-xs">
              <span className="text-navy-500">
                Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={offset === 0}
                  onClick={() => setOffset((p) => Math.max(0, p - PAGE_SIZE))}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={offset + PAGE_SIZE >= total}
                  onClick={() => setOffset((p) => p + PAGE_SIZE)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
