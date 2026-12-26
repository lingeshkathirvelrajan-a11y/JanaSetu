import React, { useEffect, useState } from 'react';
import { FolderKanban } from 'lucide-react';
import { Badge } from '../../components/Badge';
import { Card, CardContent } from '../../components/Card';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { TransparencyNav } from '../../components/TransparencyNav';
import { fetchPublicProjects } from '../../services/taxonomyService';
import type { PublicProject } from '../../types/taxonomy';
import { formatDateTime } from '../../utils/issueDisplay';

function formatInr(amount: number | null): string {
  if (amount === null || Number.isNaN(amount)) return 'Not listed';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount);
}

export const PublicProjectsPage: React.FC = () => {
  const [projects, setProjects] = useState<PublicProject[]>([]);
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchPublicProjects()
      .then((res) => {
        if (!active) return;
        setProjects(res.items);
        setNotice(res.data_notice || 'Simulated demonstration data — Coimbatore pilot');
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load public projects directory.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="pb-5">
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <Badge tone="teal">Public Projects Directory</Badge>
          <Badge tone="saffron">Simulated Coimbatore Pilot Data</Badge>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 tracking-tight">
          Source-Attributed Civic Projects
        </h1>
        <p className="text-sm text-navy-600 mt-1 max-w-3xl">
          Live records from <code>GET /api/v1/public/projects</code>. {notice}
        </p>
      </div>

      <TransparencyNav />

      {loading && <LoadingState label="Loading public civic projects..." />}
      {!loading && error && <ErrorBanner title="Could not load projects" message={error} />}

      {!loading && !error && projects.length === 0 && (
        <Card>
          <CardContent className="py-12 text-center text-sm text-navy-500">
            No public projects are currently published.
          </CardContent>
        </Card>
      )}

      {!loading && !error && projects.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {projects.map((proj) => (
            <Card key={proj.id}>
              <CardContent className="flex flex-col h-full justify-between space-y-4">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-navy-50 text-navy-800 border border-navy-200">
                      {proj.project_code}
                    </span>
                    <Badge tone="blue">{proj.status.replace(/_/g, ' ')}</Badge>
                    <Badge tone={proj.source_type === 'simulated' ? 'saffron' : 'teal'}>
                      {proj.source_type.replace(/_/g, ' ')}
                    </Badge>
                  </div>
                  <h2 className="text-base font-semibold text-navy-900 flex items-start gap-2">
                    <FolderKanban className="w-4 h-4 text-blue-700 mt-1 shrink-0" aria-hidden="true" />
                    <span>{proj.title_en}</span>
                  </h2>
                  <p className="text-xs text-navy-700 leading-relaxed">{proj.description}</p>
                </div>

                <dl className="grid grid-cols-2 gap-2 pt-3 border-t border-navy-100 text-xs">
                  <div>
                    <dt className="text-navy-500">Region</dt>
                    <dd className="font-medium text-navy-900">{proj.region_name}</dd>
                  </div>
                  <div>
                    <dt className="text-navy-500">Department</dt>
                    <dd className="font-medium text-navy-900">
                      {proj.department_name || 'Not assigned'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-navy-500">Estimated Budget</dt>
                    <dd className="font-medium text-navy-900">
                      {formatInr(proj.estimated_budget_inr)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-navy-500">Last Updated</dt>
                    <dd className="font-medium text-navy-900">
                      {formatDateTime(proj.last_updated_at)}
                    </dd>
                  </div>
                  <div className="col-span-2">
                    <dt className="text-navy-500">Source Attribution</dt>
                    <dd className="font-medium text-navy-900">{proj.source_name}</dd>
                  </div>
                </dl>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
