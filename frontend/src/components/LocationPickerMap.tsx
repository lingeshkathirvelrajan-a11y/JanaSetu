import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Crosshair, MapPin } from 'lucide-react';
import { Button } from './Button';
import type { LocationSource } from '../types/issue';

// Default center: Coimbatore, Tamil Nadu, India
export const COIMBATORE_CENTER: [number, number] = [11.0168, 76.9558];

interface LocationPickerMapProps {
  latitude: number | null;
  longitude: number | null;
  onChange: (lat: number, lng: number, source: LocationSource) => void;
}

/**
 * Custom crisp SVG marker icon so Vite bundling never hits missing Leaflet PNG asset paths.
 */
const pinIcon = L.divIcon({
  className: 'janasetu-map-pin',
  html: `
    <div style="width:28px;height:28px;display:flex;align-items:center;justify-content:center;">
      <svg width="28" height="28" viewBox="0 0 24 24" fill="#c96f10" stroke="#0b1726" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path>
        <circle cx="12" cy="10" r="3" fill="#ffffff" stroke="#0b1726" stroke-width="1.5"></circle>
      </svg>
    </div>
  `,
  iconSize: [28, 28],
  iconAnchor: [14, 28],
});

export const LocationPickerMap: React.FC<LocationPickerMapProps> = ({
  latitude,
  longitude,
  onChange,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.Marker | null>(null);
  const onChangeRef = useRef(onChange);

  const [geoLoading, setGeoLoading] = useState(false);
  const [geoMessage, setGeoMessage] = useState<string | null>(null);

  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);

  // Initialize Leaflet map once and clean up strictly on unmount
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const initialCenter: [number, number] =
      latitude !== null && longitude !== null ? [latitude, longitude] : COIMBATORE_CENTER;

    const map = L.map(containerRef.current, {
      center: initialCenter,
      zoom: 13,
      scrollWheelZoom: true,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map);

    map.on('click', (e: L.LeafletMouseEvent) => {
      const nextLat = Number(e.latlng.lat.toFixed(6));
      const nextLng = Number(e.latlng.lng.toFixed(6));
      setGeoMessage(null);
      onChangeRef.current(nextLat, nextLng, 'map_pin');
    });

    mapRef.current = map;

    // Ensure proper tile rendering if container size settles after mount
    const timer = window.setTimeout(() => map.invalidateSize(), 150);

    return () => {
      window.clearTimeout(timer);
      map.off();
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Sync marker position whenever latitude/longitude changes externally or via click
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (latitude === null || longitude === null) {
      if (markerRef.current) {
        markerRef.current.off();
        markerRef.current.remove();
        markerRef.current = null;
      }
      return;
    }

    const latLng: [number, number] = [latitude, longitude];
    if (!markerRef.current) {
      const marker = L.marker(latLng, { icon: pinIcon, draggable: true }).addTo(map);
      marker.on('dragend', () => {
        const pos = marker.getLatLng();
        onChangeRef.current(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)), 'map_pin');
      });
      markerRef.current = marker;
    } else {
      markerRef.current.setLatLng(latLng);
    }
  }, [latitude, longitude]);

  const handleUseMyLocation = () => {
    setGeoMessage(null);
    if (!navigator.geolocation) {
      setGeoMessage('Browser geolocation is unavailable. Click on the map or enter coordinates manually.');
      return;
    }
    setGeoLoading(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const nextLat = Number(position.coords.latitude.toFixed(6));
        const nextLng = Number(position.coords.longitude.toFixed(6));
        onChangeRef.current(nextLat, nextLng, 'browser_gps');
        mapRef.current?.setView([nextLat, nextLng], 16);
        setGeoLoading(false);
        setGeoMessage('Location updated from browser GPS. Drag the marker to fine-tune if needed.');
      },
      (err) => {
        setGeoLoading(false);
        if (err.code === err.PERMISSION_DENIED) {
          setGeoMessage(
            'Location permission was denied. You can click anywhere on the map or type coordinates manually.'
          );
        } else {
          setGeoMessage('Could not determine your location. Click on the map to place a pin manually.');
        }
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-navy-600 flex items-center gap-1.5">
          <MapPin className="w-3.5 h-3.5 text-saffron-600 shrink-0" aria-hidden="true" />
          Click the map to place a pin (centred on Coimbatore), or drag the marker to adjust.
        </p>
        <Button
          variant="outline"
          size="sm"
          onClick={handleUseMyLocation}
          disabled={geoLoading}
        >
          <Crosshair className="w-3.5 h-3.5" aria-hidden="true" />
          {geoLoading ? 'Locating...' : 'Use My Location (Optional)'}
        </Button>
      </div>

      {geoMessage && (
        <p role="status" className="text-xs text-navy-700 bg-navy-50 border border-navy-100 rounded-lg px-3 py-2">
          {geoMessage}
        </p>
      )}

      <div
        ref={containerRef}
        className="w-full h-72 sm:h-80 rounded-xl border border-navy-200 overflow-hidden z-0"
        aria-label="Interactive Coimbatore map to select civic issue location"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div>
          <label htmlFor="manual-lat" className="block font-medium text-navy-700 mb-1">
            Latitude (-90 to 90)
          </label>
          <input
            id="manual-lat"
            type="number"
            step="any"
            min={-90}
            max={90}
            value={latitude ?? ''}
            onChange={(e) => {
              const raw = e.target.value;
              if (!raw) return;
              const num = Number(raw);
              if (!Number.isNaN(num) && num >= -90 && num <= 90) {
                onChange(num, longitude ?? COIMBATORE_CENTER[1], 'manual');
                mapRef.current?.setView([num, longitude ?? COIMBATORE_CENTER[1]], Math.max(mapRef.current.getZoom(), 14));
              }
            }}
            placeholder="e.g. 11.0168"
            className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 font-mono focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
          />
        </div>
        <div>
          <label htmlFor="manual-lng" className="block font-medium text-navy-700 mb-1">
            Longitude (-180 to 180)
          </label>
          <input
            id="manual-lng"
            type="number"
            step="any"
            min={-180}
            max={180}
            value={longitude ?? ''}
            onChange={(e) => {
              const raw = e.target.value;
              if (!raw) return;
              const num = Number(raw);
              if (!Number.isNaN(num) && num >= -180 && num <= 180) {
                onChange(latitude ?? COIMBATORE_CENTER[0], num, 'manual');
                mapRef.current?.setView([latitude ?? COIMBATORE_CENTER[0], num], Math.max(mapRef.current.getZoom(), 14));
              }
            }}
            placeholder="e.g. 76.9558"
            className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 font-mono focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
          />
        </div>
      </div>
    </div>
  );
};
