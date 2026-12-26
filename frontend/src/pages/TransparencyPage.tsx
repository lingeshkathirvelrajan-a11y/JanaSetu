import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock,
  FolderKanban,
  ListChecks,
  Map,
  ShieldCheck,
} from 'lucide-react';
import { Badge } from '../components/Badge';
import { Card, CardContent, CardHeader } from '../components/Card';
import { ErrorBanner, LoadingState } from '../components/FeedbackStates';
import { TransparencyNav } from '../components/TransparencyNav';
import { fetchPublicDepartmentSummary, fetchPublicStats } from '../services/publicService';
import type { PublicDepartmentActivity, PublicStatsResponse } from '../types/public';
import { getPriorityDisplay, getStatusDisplay } from '../utils/issueDisplay';

function pct(count: number, total: number): number {
  if (total <= 0) return 0;
  return Math.round((count / total) * 100);
}

export const TransparencyPage: React.FC = () => {
  const [stats, setStats] = useState<PublicStatsResponse | null>(null);
  const [departments, setDepartments] = useState<PublicDepartmentActivity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([fetchPublicStats(), fetchPublicDepartmentSummary()])
      .then(([statsRes, deptRes]) => {
        if (!active) return;
        setStats(statsRes);
        setDepartments(deptRes.items);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load public transparency statistics from the backend API.'
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const total = stats?.total_issues ?? 0;
  const statusEntries = Object.entries(stats?.by_status ?? {}).sort((a, b) => b[1] - a[1]);
  const priorityEntries = Object.entries(stats?.by_priority ?? {}).sort((a, b) => b[1] - a[1]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="pb-5">
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <Badge tone="teal">Public Transparency Portal</Badge>
          <Badge tone="saffron">Simulated Coimbatore Pilot Data</Badge>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 tracking-tight">
          Civic Accountability Dashboard
        </h1>
        <p className="text-sm text-navy-600 mt-1 max-w-3xl">
          Live, unauthenticated aggregates of publicly permitted civic issues. No personal citizen
          identities, contact details, exact addresses, or internal staff notes are exposed.
        </p>
        {stats?.data_notice && (
          <p className="text-xs font-medium text-saffron-700 mt-2">Notice: {stats.data_notice}</p>
        )}
      </div>

      <TransparencyNav />

      {loading && <LoadingState label="Loading public transparency metrics..." />}
      {!loading && error && <ErrorBanner title="Could not load public data" message={error} />}

      {!loading && !error && stats && (
        <div className="space-y-8">
          {/* 6 Live KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
            {[
              { label: 'Total Public', value: stats.total_issues, tone: 'text-navy-900' },
              { label: 'Open Queue', value: stats.open_issues, tone: 'text-saffron-700' },
              { label: 'In Progress', value: stats.in_progress_issues, tone: 'text-blue-800' },
              {
                label: 'Pending Verification',
                value: stats.pending_verification_issues,
                tone: 'text-amber-700',
              },
              { label: 'Resolved', value: stats.resolved_issues, tone: 'text-civicteal-700' },
              { label: 'Closed', value: stats.closed_issues, tone: 'text-slate-700' },
            ].map((kpi) => (
              <Card key={kpi.label}>
                <CardContent className="space-y-1">
                  <p className={`text-2xl font-bold ${kpi.tone}`}>{kpi.value}</p>
                  <p className="text-xs text-navy-600 font-medium">{kpi.label}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Quick Explore Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Link to="/transparency/map" className="group">
              <Card className="h-full hover:border-navy-300 transition-colors">
                <CardContent className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="text-sm font-semibold text-navy-900 flex items-center gap-1.5">
                      <Map className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                      Approximate Issue Map
                    </p>
                    <p className="text-xs text-navy-600">
                      Explore rounded (~110 m grid) public issue markers on OpenStreetMap.
                    </p>
                  </div>
                  <ArrowRight className="w-4 h-4 text-navy-400 group-hover:text-navy-900 shrink-0 mt-0.5" />
                </CardContent>
              </Card>
            </Link>
            <Link to="/transparency/issues" className="group">
              <Card className="h-full hover:border-navy-300 transition-colors">
                <CardContent className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="text-sm font-semibold text-navy-900 flex items-center gap-1.5">
                      <ListChecks className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                      Browse Public Issues
                    </p>
                    <p className="text-xs text-navy-600">
                      Filter public summaries, anonymised verification status &amp; community ratings.
                    </p>
                  </div>
                  <ArrowRight className="w-4 h-4 text-navy-400 group-hover:text-navy-900 shrink-0 mt-0.5" />
                </CardContent>
              </Card>
            </Link>
            <Link to="/transparency/projects" className="group">
              <Card className="h-full hover:border-navy-300 transition-colors">
                <CardContent className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="text-sm font-semibold text-navy-900 flex items-center gap-1.5">
                      <FolderKanban className="w-4 h-4 text-blue-700" aria-hidden="true" />
                      Public Civic Projects
                    </p>
                    <p className="text-xs text-navy-600">
                      Source-attributed demonstration civic works directory.
                    </p>
                  </div>
                  <ArrowRight className="w-4 h-4 text-navy-400 group-hover:text-navy-900 shrink-0 mt-0.5" />
                </CardContent>
              </Card>
            </Link>
          </div>

          {/* Distributions: Status, Priority, Category */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-navy-700" aria-hidden="true" />
                  By Status
                </h2>
              </CardHeader>
              <CardContent className="space-y-3">
                {statusEntries.length === 0 ? (
                  <p className="text-xs text-navy-500">No public issues recorded yet.</p>
                ) : (
                  statusEntries.map(([st, count]) => {
                    const meta = getStatusDisplay(st);
                    const width = pct(count, total);
                    return (
                      <div key={st} className="space-y-1 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-navy-800">{meta.label}</span>
                          <span className="font-mono text-navy-600">
                            {count} ({width}%)
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-navy-100 overflow-hidden">
                          <div className="h-full bg-navy-800 rounded-full" style={{ width: `${width}%` }} />
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                  By Priority
                </h2>
              </CardHeader>
              <CardContent className="space-y-3">
                {priorityEntries.length === 0 ? (
                  <p className="text-xs text-navy-500">No public issues recorded yet.</p>
                ) : (
                  priorityEntries.map(([prio, count]) => {
                    const meta = getPriorityDisplay(prio);
                    const width = pct(count, total);
                    return (
                      <div key={prio} className="space-y-1 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-navy-800">{meta.label}</span>
                          <span className="font-mono text-navy-600">
                            {count} ({width}%)
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-navy-100 overflow-hidden">
                          <div className="h-full bg-saffron-500 rounded-full" style={{ width: `${width}%` }} />
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                  By Category
                </h2>
              </CardHeader>
              <CardContent className="space-y-3">
                {stats.by_category.length === 0 ? (
                  <p className="text-xs text-navy-500">No public issues recorded yet.</p>
                ) : (
                  stats.by_category.map((cat) => {
                    const width = pct(cat.count, total);
                    return (
                      <div key={cat.category_code} className="space-y-1 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-navy-800 truncate">{cat.category_name}</span>
                          <span className="font-mono text-navy-600 shrink-0">
                            {cat.count} ({width}%)
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-navy-100 overflow-hidden">
                          <div className="h-full bg-civicteal-600 rounded-full" style={{ width: `${width}%` }} />
                        </div>
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>

          {/* Department Activity Summary Table */}
          <Card>
            <CardHeader>
              <h2 className="text-base font-semibold text-navy-900 flex items-center gap-2">
                <Building2 className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
                Department Activity Summary (Public Issues)
              </h2>
              <p className="text-xs text-navy-500 mt-0.5">
                Aggregated from live database records. All departments and SLA targets are simulated
                for the Coimbatore pilot.
              </p>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-navy-50 text-navy-700 text-xs uppercase tracking-wider">
                  <tr>
                    <th className="px-5 py-3">Department</th>
                    <th className="px-5 py-3">Level</th>
                    <th className="px-5 py-3 text-right">Total</th>
                    <th className="px-5 py-3 text-right">Open</th>
                    <th className="px-5 py-3 text-right">Resolved / Closed</th>
                    <th className="px-5 py-3 text-right">Avg Resolution</th>
                    <th className="px-5 py-3 text-right">SLA Target (Sim.)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-100">
                  {departments.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-5 py-8 text-center text-xs text-navy-500">
                        No active department summaries available.
                      </td>
                    </tr>
                  ) : (
                    departments.map((d) => (
                      <tr key={d.department_code} className="hover:bg-navy-50/40">
                        <td className="px-5 py-3 font-medium text-navy-900">
                          {d.department_name}
                          {d.is_simulated && (
                            <Badge tone="saffron" className="ml-2">
                              Sim
                            </Badge>
                          )}
                        </td>
                        <td className="px-5 py-3 text-xs text-navy-600">{d.government_level_name}</td>
                        <td className="px-5 py-3 text-right font-mono text-navy-900">{d.total_issues}</td>
                        <td className="px-5 py-3 text-right font-mono text-saffron-700">{d.open_issues}</td>
                        <td className="px-5 py-3 text-right font-mono text-civicteal-700">
                          {d.resolved_or_closed_issues}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-navy-700">
                          {d.avg_resolution_hours !== null ? `${d.avg_resolution_hours.toFixed(1)} h` : '—'}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-navy-600">
                          {d.sla_target_hours} h
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
