import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Info, RefreshCw } from 'lucide-react';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { TransparencyNav } from '../../components/TransparencyNav';
import { COIMBATORE_CENTER } from '../../components/LocationPickerMap';
import { fetchPublicMapPoints } from '../../services/publicService';
import { fetchCategories, fetchRegions } from '../../services/taxonomyService';
import type { PublicMapPoint } from '../../types/public';
import type { AdministrativeRegion, IssueCategory } from '../../types/taxonomy';
import { getStatusDisplay } from '../../utils/issueDisplay';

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

function markerColor(status: string): string {
  if (status === 'resolved' || status === 'closed') return '#0f766e';
  if (status === 'disputed' || status === 'reopened') return '#b45309';
  if (status === 'in_progress' || status === 'pending_verification') return '#1d4ed8';
  return '#1e293b';
}

export const PublicMapPage: React.FC = () => {
  const navigate = useNavigate();
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  const [categories, setCategories] = useState<IssueCategory[]>([]);
  const [regions, setRegions] = useState<AdministrativeRegion[]>([]);
  const [categoryCode, setCategoryCode] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [regionCode, setRegionCode] = useState('');

  const [points, setPoints] = useState<PublicMapPoint[]>([]);
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([fetchCategories(), fetchRegions()])
      .then(([catRes, regRes]) => {
        setCategories(catRes.items);
        setRegions(regRes.items);
      })
      .catch(() => {});
  }, []);

  const loadPoints = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchPublicMapPoints({
        category_code: categoryCode || undefined,
        status: statusFilter || undefined,
        region_code: regionCode || undefined,
        limit: 200,
      });
      setPoints(res.items);
      setNotice(res.data_notice);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load public issue map.');
    } finally {
      setLoading(false);
    }
  }, [categoryCode, regionCode, statusFilter]);

  useEffect(() => {
    void loadPoints();
  }, [loadPoints]);

  // Initialize Leaflet map once and clean up strictly on unmount
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;
    const map = L.map(mapContainerRef.current, {
      center: COIMBATORE_CENTER,
      zoom: 12,
      scrollWheelZoom: true,
    });
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  // Render rounded public markers safely using DOM nodes (zero unsafe HTML interpolation)
  useEffect(() => {
    const group = layerGroupRef.current;
    const map = mapRef.current;
    if (!group || !map) return;

    group.clearLayers();
    const validLatLngs: Array<[number, number]> = [];

    for (const pt of points) {
      if (
        typeof pt.public_lat !== 'number' ||
        typeof pt.public_lng !== 'number' ||
        Number.isNaN(pt.public_lat) ||
        Number.isNaN(pt.public_lng)
      ) {
        continue;
      }
      validLatLngs.push([pt.public_lat, pt.public_lng]);

      const marker = L.circleMarker([pt.public_lat, pt.public_lng], {
        radius: 9,
        color: '#ffffff',
        weight: 2,
        fillColor: markerColor(pt.status),
        fillOpacity: 0.88,
      });

      const popupEl = document.createElement('div');
      popupEl.style.fontSize = '12px';
      popupEl.style.lineHeight = '1.45';
      popupEl.style.minWidth = '180px';

      const refEl = document.createElement('div');
      refEl.style.fontWeight = '700';
      refEl.style.fontFamily = 'monospace';
      refEl.textContent = pt.reference_code;
      popupEl.appendChild(refEl);

      const catEl = document.createElement('div');
      catEl.textContent = `${pt.category_name} • ${getStatusDisplay(pt.status).label}`;
      popupEl.appendChild(catEl);

      const regEl = document.createElement('div');
      regEl.style.color = '#475569';
      regEl.textContent = `${pt.region_name}${pt.department_name ? ` • ${pt.department_name}` : ''}`;
      popupEl.appendChild(regEl);

      const coordEl = document.createElement('div');
      coordEl.style.fontSize = '11px';
      coordEl.style.color = '#64748b';
      coordEl.textContent = `Approx: ${pt.public_lat.toFixed(3)}, ${pt.public_lng.toFixed(3)}`;
      popupEl.appendChild(coordEl);

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = 'View public summary →';
      btn.style.marginTop = '6px';
      btn.style.color = '#0f766e';
      btn.style.fontWeight = '600';
      btn.style.background = 'transparent';
      btn.style.border = 'none';
      btn.style.padding = '0';
      btn.style.cursor = 'pointer';
      btn.addEventListener('click', () => navigate(`/transparency/issues/${pt.id}`));
      popupEl.appendChild(btn);

      marker.bindPopup(popupEl);
      marker.addTo(group);
    }

    if (validLatLngs.length > 0) {
      map.fitBounds(L.latLngBounds(validLatLngs), { padding: [36, 36], maxZoom: 14 });
    } else {
      map.setView(COIMBATORE_CENTER, 12);
    }
  }, [navigate, points]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="pb-5">
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <Badge tone="teal">Approximate Public Map</Badge>
          <Badge tone="saffron">Simulated Coimbatore Pilot Data</Badge>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 tracking-tight">
          Aggregated Public Issue Map
        </h1>
        <p className="text-sm text-navy-600 mt-1 max-w-3xl">
          Interactive OpenStreetMap view showing publicly permitted civic issues. {notice}
        </p>
      </div>

      <TransparencyNav />

      <div className="mb-4 rounded-lg border border-civicteal-200 bg-civicteal-50/70 px-4 py-2.5 text-xs text-civicteal-900 flex items-start gap-2">
        <Info className="w-4 h-4 shrink-0 mt-0.5 text-civicteal-700" aria-hidden="true" />
        <p>
          <strong>Privacy protection:</strong> Map pins use rounded grid coordinates (~110 m
          approximation). Exact residential addresses and private coordinates are never sent to this
          page.
        </p>
      </div>

      <Card className="mb-6">
        <CardContent className="flex flex-wrap items-end gap-3 text-xs">
          <div className="min-w-[160px] flex-1">
            <label htmlFor="pub-map-cat" className="block font-medium text-navy-700 mb-1">
              Category
            </label>
            <select
              id="pub-map-cat"
              value={categoryCode}
              onChange={(e) => setCategoryCode(e.target.value)}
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
          <div className="min-w-[160px] flex-1">
            <label htmlFor="pub-map-status" className="block font-medium text-navy-700 mb-1">
              Status
            </label>
            <select
              id="pub-map-status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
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
          <div className="min-w-[160px] flex-1">
            <label htmlFor="pub-map-region" className="block font-medium text-navy-700 mb-1">
              Region
            </label>
            <select
              id="pub-map-region"
              value={regionCode}
              onChange={(e) => setRegionCode(e.target.value)}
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
          <Button variant="outline" size="sm" onClick={() => void loadPoints()}>
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            Refresh
          </Button>
        </CardContent>
      </Card>

      {error && (
        <div className="mb-4">
          <ErrorBanner title="Map unavailable" message={error} />
        </div>
      )}

      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-navy-900">
            Showing {points.length} approximate public marker{points.length === 1 ? '' : 's'}
          </h2>
          <div className="flex flex-wrap gap-3 text-[11px] text-navy-600">
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-2.5 rounded-full bg-[#1e293b]" /> Open
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-2.5 rounded-full bg-[#1d4ed8]" /> Active / Pending Verify
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-2.5 rounded-full bg-[#b45309]" /> Disputed / Reopened
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-2.5 rounded-full bg-[#0f766e]" /> Resolved / Closed
            </span>
          </div>
        </CardHeader>
        <CardContent className="relative p-0 overflow-hidden rounded-b-xl">
          {loading && (
            <div className="absolute inset-0 z-[500] bg-white/75 flex items-center justify-center">
              <LoadingState label="Loading map markers..." />
            </div>
          )}
          <div ref={mapContainerRef} className="w-full h-[460px] bg-navy-50" />
          {!loading && !error && points.length === 0 && (
            <p className="text-xs text-navy-500 text-center py-3 border-t border-navy-100">
              No public issues match the selected filters.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
