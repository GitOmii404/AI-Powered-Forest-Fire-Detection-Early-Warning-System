import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix Leaflet's default icon paths when bundled with Vite
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
});

function formatLastSeen(ts) {
  if (!ts) return 'Unknown';
  try {
    const timeMs = typeof ts === 'number' ? (ts > 1e11 ? ts : ts * 1000) : new Date(ts).getTime();
    if (isNaN(timeMs)) return 'Unknown';
    const diffSec = Math.max(0, Math.floor((Date.now() - timeMs) / 1000));
    if (diffSec < 60) return `${diffSec}s ago`;
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
    return `${Math.floor(diffSec / 3600)}h ago`;
  } catch {
    return 'Unknown';
  }
}

function getNodeColor(node) {
  if (node.status === 'OFFLINE') return '#6b7280'; // Gray
  if (node.status === 'FIRE' || node.fuzzy_risk === 'Extreme' || node.flame) return '#ef4444'; // Red
  if (node.status === 'WARNING' || node.fuzzy_risk === 'High') return '#f97316'; // Orange
  if (node.fuzzy_risk === 'Medium') return '#fbbf24'; // Amber
  return '#10b981'; // Emerald Safe
}

function getNodeStatusLabel(node) {
  if (node.status === 'OFFLINE') return 'OFFLINE';
  if (node.status === 'FIRE' || node.fuzzy_risk === 'Extreme' || node.flame) return 'FIRE';
  if (node.status === 'WARNING' || node.fuzzy_risk === 'High') return 'WARNING';
  if (node.fuzzy_risk === 'Medium') return 'MODERATE';
  return 'SAFE';
}

export default function HeatmapGrid({ nodes = [], onSelectNode }) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markersLayerRef = useRef(null);

  // Initialize Leaflet Map
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    // Default center: Maharashtra Western Ghats forest zone
    const map = L.map(mapContainerRef.current, {
      center: [19.052, 73.861],
      zoom: 12,
      minZoom: 5,
      maxZoom: 18,
      scrollWheelZoom: true,
    });

    // Dark cartographic tile layer with fallback to OSM
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 18,
    }).addTo(map);

    markersLayerRef.current = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      markersLayerRef.current = null;
    };
  }, []);

  // Sync Markers with Live Node Telemetry
  useEffect(() => {
    const map = mapInstanceRef.current;
    const markersLayer = markersLayerRef.current;
    if (!map || !markersLayer) return;

    markersLayer.clearLayers();

    if (!nodes || nodes.length === 0) return;

    const latLngs = [];

    nodes.forEach((node) => {
      // Derive real lat/lon, using Maharashtra offsets if coordinates absent
      const lat = node.latitude ?? (19.0520 + (node.y ?? 0) * 0.005);
      const lon = node.longitude ?? (73.8610 + (node.x ?? 0) * 0.005);
      const color = getNodeColor(node);
      const statusLabel = getNodeStatusLabel(node);
      const lastSeen = formatLastSeen(node.last_active);

      latLngs.push([lat, lon]);

      // Outer ripple marker for active fire
      if (statusLabel === 'FIRE') {
        const pulseCircle = L.circleMarker([lat, lon], {
          radius: 18,
          color: '#ef4444',
          fillColor: '#ef4444',
          fillOpacity: 0.2,
          weight: 1,
        });
        markersLayer.addLayer(pulseCircle);
      }

      // Main sensor circle marker
      const marker = L.circleMarker([lat, lon], {
        radius: 10,
        fillColor: color,
        color: '#ffffff',
        weight: 2,
        opacity: 0.9,
        fillOpacity: 0.9,
      });

      // Interactive popup
      const popupHtml = `
        <div style="font-family: ui-monospace, monospace; font-size: 11px; min-width: 175px; color: #111827; line-height: 1.4;">
          <div style="font-weight: bold; font-size: 12px; border-bottom: 1px solid #e5e7eb; padding-bottom: 4px; margin-bottom: 6px;">
            ${node.name || node.id}
          </div>
          <div><strong>Status:</strong> <span style="color: ${color}; font-weight: bold;">${statusLabel}</span></div>
          <div><strong>Last Seen:</strong> ${lastSeen}</div>
          <div><strong>Temp:</strong> ${node.temperature !== undefined ? `${node.temperature.toFixed(1)}°C` : '--'}</div>
          <div><strong>Humidity:</strong> ${node.humidity !== undefined ? `${node.humidity.toFixed(1)}%` : '--'}</div>
          <div><strong>Smoke:</strong> ${node.smoke_ppm !== undefined ? `${node.smoke_ppm.toFixed(0)} ppm` : '--'}</div>
          <div><strong>Wind:</strong> ${node.wind_speed !== undefined ? `${node.wind_speed.toFixed(1)} km/h` : '--'} ${node.wind_direction || ''}</div>
          <div><strong>Battery:</strong> ${node.battery_level !== undefined ? `${node.battery_level.toFixed(0)}%` : '--'}</div>
          <div style="margin-top: 6px; padding-top: 4px; border-top: 1px dashed #e5e7eb; font-size: 9px; color: #6b7280;">
            Lat: ${lat.toFixed(4)}, Lon: ${lon.toFixed(4)}
          </div>
        </div>
      `;

      marker.bindPopup(popupHtml);

      marker.on('click', () => {
        if (onSelectNode) onSelectNode(node.id);
      });

      markersLayer.addLayer(marker);
    });

    // Auto-fit bounds if nodes exist
    if (latLngs.length > 0) {
      try {
        const bounds = L.latLngBounds(latLngs);
        map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 });
      } catch {
        map.setView(latLngs[0], 12);
      }
    }
  }, [nodes, onSelectNode]);

  return (
    <div className="glass-card p-5 flex flex-col h-[450px]">
      <div className="mb-3 flex justify-between items-center">
        <div>
          <h3 className="text-base font-bold text-on-surface">Geospatial Risk Map</h3>
          <p className="text-xs text-on-surface-variant font-mono">
            Interactive Leaflet map showing live nodes by Lat/Lon, status & last-seen
          </p>
        </div>
        <div className="text-[10px] font-mono text-primary bg-primary/10 border border-primary/20 px-2.5 py-1 rounded">
          {nodes.length} Nodes Mapped
        </div>
      </div>

      {/* Leaflet map container */}
      <div className="flex-1 relative rounded-xl overflow-hidden border border-outline-variant/30 z-0">
        <div ref={mapContainerRef} className="w-full h-full" />
      </div>

      {/* Map Legend */}
      <div className="flex flex-wrap justify-center gap-5 mt-3 text-[10px] font-mono text-on-surface-variant uppercase">
        <div className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 shadow-sm" />
          <span>Safe</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-amber-400 shadow-sm" />
          <span>Moderate</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-orange-500 shadow-sm" />
          <span>Warning</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-red-600 shadow-sm animate-pulse" />
          <span>Fire Alert</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-gray-500 shadow-sm" />
          <span>Offline</span>
        </div>
      </div>
    </div>
  );
}
