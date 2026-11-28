import React, { useState, useEffect, useRef } from 'react';
import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';
import { Flame, Compass, Play, RotateCcw, AlertTriangle, Thermometer, Droplets, Wind, MapPin } from 'lucide-react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const GRID_SIZE = 7; // 7x7 = 49 high-resolution sector mesh
const MAX_NODES = GRID_SIZE * GRID_SIZE;
const BASE_LAT = 19.0520;
const BASE_LON = 73.8610;

function formatLastSeen(ts) {
  if (!ts) return 'Just now';
  try {
    const timeMs = typeof ts === 'number' ? (ts > 1e11 ? ts : ts * 1000) : new Date(ts).getTime();
    if (isNaN(timeMs)) return 'Just now';
    const diffSec = Math.max(0, Math.floor((Date.now() - timeMs) / 1000));
    if (diffSec < 60) return `${diffSec}s ago`;
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
    return `${Math.floor(diffSec / 3600)}h ago`;
  } catch {
    return 'Just now';
  }
}

export default function ForestHeatmapPage() {
  const [nodes, setNodes] = useState([]);
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [windAngle, setWindAngle] = useState(45); // Degrees (0 is North, 90 is East)
  const [windSpeed, setWindSpeed] = useState(15); // km/h
  const [selectedNodeHistory, setSelectedNodeHistory] = useState([]);

  const simIntervalRef = useRef(null);
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markersLayerRef = useRef(null);

  // Initialize nodes with real geographic coordinates in Western Ghats, Maharashtra
  const initializeGrid = () => {
    const newNodes = [];
    for (let r = 0; r < GRID_SIZE; r++) {
      for (let c = 0; c < GRID_SIZE; c++) {
        const id = `SEC-${r}-${c}`;
        const latitude = BASE_LAT + (r - Math.floor(GRID_SIZE / 2)) * 0.0075 + (Math.random() - 0.5) * 0.001;
        const longitude = BASE_LON + (c - Math.floor(GRID_SIZE / 2)) * 0.0075 + (Math.random() - 0.5) * 0.001;

        newNodes.push({
          id,
          name: `Forest Sector ${r * GRID_SIZE + c + 1}`,
          latitude,
          longitude,
          r,
          c,
          temperature: 20 + Math.random() * 5,
          humidity: 48 + Math.random() * 8,
          smoke_ppm: 10 + Math.random() * 5,
          wind_speed: windSpeed,
          wind_direction: 'NE',
          status: 'SAFE', // SAFE, WARNING, FIRE, OFFLINE
          risk_level: 'Low',
          risk_score: 8 + Math.random() * 8,
          accumulation: 0,
          last_active: new Date().toISOString()
        });
      }
    }
    setNodes(newNodes);
    setSelectedNodeId(newNodes[Math.floor(MAX_NODES / 2)].id);
  };

  useEffect(() => {
    initializeGrid();
    return () => clearInterval(simIntervalRef.current);
  }, []);

  // Initialize Leaflet Map
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [BASE_LAT, BASE_LON],
      zoom: 13,
      minZoom: 8,
      maxZoom: 18,
      scrollWheelZoom: true,
    });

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

  const getNodeColor = (status, risk) => {
    if (status === 'OFFLINE') return '#6b7280';
    if (status === 'FIRE' || risk === 'Extreme') return '#ef4444';
    if (status === 'WARNING' || risk === 'High') return '#f97316';
    if (risk === 'Medium') return '#fbbf24';
    return '#10b981';
  };

  // Render Leaflet markers whenever nodes state updates
  useEffect(() => {
    const map = mapInstanceRef.current;
    const markersLayer = markersLayerRef.current;
    if (!map || !markersLayer || nodes.length === 0) return;

    markersLayer.clearLayers();

    nodes.forEach((node) => {
      const isSelected = node.id === selectedNodeId;
      const color = getNodeColor(node.status, node.risk_level);
      const isFire = node.status === 'FIRE';

      if (isFire) {
        const pulse = L.circleMarker([node.latitude, node.longitude], {
          radius: 16,
          color: '#ef4444',
          fillColor: '#ef4444',
          fillOpacity: 0.25,
          weight: 1,
        });
        markersLayer.addLayer(pulse);
      }

      const marker = L.circleMarker([node.latitude, node.longitude], {
        radius: isSelected ? 12 : 9,
        fillColor: color,
        color: isSelected ? '#38ef7d' : '#ffffff',
        weight: isSelected ? 3 : 1.5,
        opacity: 1,
        fillOpacity: 0.9,
      });

      const popupHtml = `
        <div style="font-family: ui-monospace, monospace; font-size: 11px; min-width: 150px; color: #111827;">
          <strong>${node.name}</strong><br/>
          Status: <span style="color: ${color}; font-weight: bold;">${node.status}</span><br/>
          Risk: <b>${node.risk_level} (${Math.round(node.risk_score)}/100)</b><br/>
          Temp: ${node.temperature?.toFixed(1)}°C<br/>
          Smoke: ${node.smoke_ppm?.toFixed(0)} ppm<br/>
          Lat: ${node.latitude.toFixed(4)}, Lon: ${node.longitude.toFixed(4)}
        </div>
      `;
      marker.bindPopup(popupHtml);

      marker.on('click', () => {
        setSelectedNodeId(node.id);
      });

      markersLayer.addLayer(marker);
    });
  }, [nodes, selectedNodeId]);

  const selectedNode = nodes.find(n => n.id === selectedNodeId);

  // Update classification history chart for the inspected node
  useEffect(() => {
    if (selectedNode) {
      const history = [];
      const baseScore = selectedNode.risk_score;
      for (let i = 9; i >= 0; i--) {
        const time = new Date(Date.now() - i * 3000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        const variance = (Math.random() - 0.5) * 6;
        const score = Math.min(Math.max(baseScore - (i * 2.2) + variance, 0), 100);
        history.push({
          time,
          'Risk Score': Math.round(score),
          'Safety Margin': Math.round(100 - score)
        });
      }
      setSelectedNodeHistory(history);
    }
  }, [selectedNodeId, selectedNode?.risk_score]);

  const handleIgniteNode = (id) => {
    setNodes(prev => prev.map(n => {
      if (n.id === id) {
        return {
          ...n,
          status: 'FIRE',
          risk_level: 'Extreme',
          risk_score: 95,
          temperature: 410,
          humidity: 6,
          smoke_ppm: 980,
          accumulation: 100,
          last_active: new Date().toISOString()
        };
      }
      return n;
    }));
  };

  const handleReset = () => {
    clearInterval(simIntervalRef.current);
    setIsSimulating(false);
    initializeGrid();
  };

  const runSimulationStep = () => {
    setNodes(prev => {
      const fireNodes = prev.filter(n => n.status === 'FIRE');
      if (fireNodes.length === 0) return prev;

      return prev.map(target => {
        if (target.status === 'FIRE') return target;

        let accumIncrement = 0;
        fireNodes.forEach(source => {
          const dLat = (target.latitude - source.latitude) * 111.0; // approx km
          const dLon = (target.longitude - source.longitude) * 111.0 * Math.cos((BASE_LAT * Math.PI) / 180);
          const distKm = Math.sqrt(dLat * dLat + dLon * dLon);

          if (distKm > 0 && distKm < 2.5) {
            const baseSpread = 2.0 / (distKm * distKm);
            const windRad = (windAngle * Math.PI) / 180;
            const spreadRad = Math.atan2(dLat, dLon);
            const alignment = Math.cos(windRad - spreadRad);
            const windMultiplier = 1 + (windSpeed * 0.05) * Math.max(0, alignment);

            accumIncrement += baseSpread * windMultiplier;
          }
        });

        if (accumIncrement > 0) {
          const nextAccum = Math.min(target.accumulation + accumIncrement * 4.0, 100);
          let status = 'SAFE';
          let risk = 'Low';
          const riskScore = target.risk_score + accumIncrement * 2.0;
          const temp = target.temperature + accumIncrement * 3.0;
          const hum = Math.max(target.humidity - accumIncrement * 2.0, 5);
          const smoke = target.smoke_ppm + accumIncrement * 18;

          if (nextAccum >= 100) {
            status = 'FIRE';
            risk = 'Extreme';
          } else if (nextAccum >= 60) {
            status = 'WARNING';
            risk = 'High';
          } else if (nextAccum >= 30) {
            status = 'WARNING';
            risk = 'Medium';
          }

          return {
            ...target,
            accumulation: nextAccum,
            status,
            risk_level: risk,
            risk_score: Math.min(riskScore, 100),
            temperature: temp,
            humidity: hum,
            smoke_ppm: smoke,
            last_active: new Date().toISOString()
          };
        }
        return target;
      });
    });
  };

  const handleToggleSimulation = () => {
    if (isSimulating) {
      clearInterval(simIntervalRef.current);
      setIsSimulating(false);
    } else {
      setIsSimulating(true);
      simIntervalRef.current = setInterval(runSimulationStep, 2000);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-surface-container/60 border border-outline-variant/30 p-4 rounded-xl">
        <div>
          <h2 className="text-base font-bold text-on-surface">Geospatial Forest Sector Heatmap</h2>
          <p className="text-xs text-on-surface-variant font-mono">
            Leaflet GIS sensor array mapped across Western Ghats forest zone ({BASE_LAT}°N, {BASE_LON}°E)
          </p>
        </div>

        {/* Controls block */}
        <div className="flex flex-wrap items-center gap-2 font-mono text-[10px]">
          <button
            onClick={handleToggleSimulation}
            className={`flex items-center gap-1 px-3 py-1.5 rounded font-bold transition-all shadow ${
              isSimulating ? 'bg-amber-500 text-black hover:bg-amber-400' : 'bg-primary text-black hover:bg-emerald-300'
            }`}
          >
            <Play className="w-3.5 h-3.5" />
            {isSimulating ? 'PAUSE SPREAD' : 'START SPREAD'}
          </button>

          <button
            onClick={handleReset}
            className="flex items-center gap-1 bg-surface-container-high hover:bg-surface-bright border border-outline-variant/30 text-on-surface px-3 py-1.5 rounded font-bold transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            RESET
          </button>
        </div>
      </div>

      {/* Adjusters Row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 bg-surface-container/30 border border-outline-variant/20 p-4 rounded-xl font-mono text-[10px] text-on-surface-variant">
        <div className="flex flex-col gap-1.5">
          <label className="flex justify-between">
            <span>WIND SPEED:</span>
            <span className="font-bold text-on-surface">{windSpeed} km/h</span>
          </label>
          <input
            type="range"
            min="0"
            max="60"
            value={windSpeed}
            onChange={(e) => setWindSpeed(Number(e.target.value))}
            className="w-full accent-primary"
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label className="flex justify-between">
            <span>WIND VECTOR HEADING:</span>
            <span className="font-bold text-on-surface">{windAngle}° (NE)</span>
          </label>
          <input
            type="range"
            min="0"
            max="360"
            value={windAngle}
            onChange={(e) => setWindAngle(Number(e.target.value))}
            className="w-full accent-primary"
          />
        </div>

        <div className="flex items-center gap-2 bg-surface-container-high/40 border border-outline-variant/20 p-2.5 rounded-lg">
          <Compass className="w-6 h-6 text-primary shrink-0 animate-spin-slow" />
          <span className="leading-normal text-[9px]">
            Physics propagation vectors scale with real geographic distance and downwind heading. Click any sector marker to trigger ignition.
          </span>
        </div>
      </div>

      {/* Main Leaflet Map & Inspection Sidebar */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Leaflet Canvas */}
        <div className="lg:col-span-8 glass-card p-5 h-[520px] flex flex-col min-h-0 relative">
          <div className="mb-3 flex justify-between items-center">
            <div>
              <h3 className="text-xs font-bold text-on-surface uppercase tracking-wider font-mono">
                Topographical Sector Map
              </h3>
              <p className="text-[9px] text-on-surface-variant font-mono">
                {nodes.length} GPS-referenced sensors rendered on OpenStreetMap
              </p>
            </div>
            <div className="flex items-center gap-1.5 text-[9px] font-mono text-primary">
              <MapPin className="w-3 h-3" />
              <span>Maharashtra Forest Belt</span>
            </div>
          </div>

          <div className="flex-1 rounded-xl overflow-hidden border border-outline-variant/30 relative z-0">
            <div ref={mapContainerRef} className="w-full h-full" />
          </div>
        </div>

        {/* Inspection Panel Drawer */}
        <div className="lg:col-span-4 flex flex-col h-full min-h-[520px]">
          <div className="glass-card p-5 flex flex-col h-full space-y-4">
            <div className="pb-2.5 border-b border-outline-variant/20 flex justify-between items-start">
              <div>
                <h3 className="text-xs font-bold text-on-surface uppercase tracking-wider font-mono">Sector Inspector</h3>
                <span className="text-[9px] text-on-surface-variant font-mono">GPS coordinate evaluation</span>
              </div>
              {selectedNode && (
                <span className={`text-[9px] font-bold font-mono px-2 py-0.5 border rounded-full ${
                  selectedNode.risk_level === 'Extreme' ? 'bg-red-500/20 text-red-400 border-red-500/30' :
                  selectedNode.risk_level === 'High' ? 'bg-orange-500/20 text-orange-400 border-orange-500/30' :
                  selectedNode.risk_level === 'Medium' ? 'bg-amber-500/20 text-amber-400 border-amber-400/30' :
                  'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                }`}>
                  {selectedNode.risk_level}
                </span>
              )}
            </div>

            {selectedNode ? (
              <div className="flex-1 flex flex-col justify-between space-y-4 font-mono text-[10px]">
                {/* Telemetries */}
                <div className="bg-surface-container-high/40 border border-outline-variant/20 p-3 rounded-lg space-y-2.5">
                  <div className="flex justify-between items-center text-primary font-bold">
                    <span>{selectedNode.name || selectedNode.id}</span>
                    <span className="text-[9px]">
                      {selectedNode.latitude.toFixed(4)}°N, {selectedNode.longitude.toFixed(4)}°E
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-[9px] text-on-surface-variant">
                    <span className="flex items-center gap-1"><Thermometer className="w-3 h-3 text-red-400" /> Temperature:</span>
                    <span className="text-right font-bold text-on-surface">{selectedNode.temperature?.toFixed(1)}°C</span>

                    <span className="flex items-center gap-1"><Droplets className="w-3 h-3 text-blue-400" /> Humidity:</span>
                    <span className="text-right font-bold text-on-surface">{selectedNode.humidity?.toFixed(1)}%</span>

                    <span className="flex items-center gap-1"><AlertTriangle className="w-3 h-3 text-amber-400" /> Smoke:</span>
                    <span className="text-right font-bold text-on-surface">{selectedNode.smoke_ppm?.toFixed(0)} ppm</span>

                    <span className="flex items-center gap-1"><Wind className="w-3 h-3 text-emerald-400" /> Wind:</span>
                    <span className="text-right font-bold text-on-surface">{selectedNode.wind_speed?.toFixed(1)} km/h</span>

                    <span className="text-on-surface-variant">Status:</span>
                    <span className="text-right font-bold text-on-surface">{selectedNode.status}</span>

                    <span className="text-on-surface-variant">Last Seen:</span>
                    <span className="text-right text-on-surface">{formatLastSeen(selectedNode.last_active)}</span>
                  </div>
                </div>

                {/* Ignition manual command */}
                {selectedNode.status !== 'FIRE' && (
                  <button
                    onClick={() => handleIgniteNode(selectedNode.id)}
                    className="w-full bg-red-600/20 border border-red-500/30 text-red-400 hover:bg-red-600 hover:text-white font-bold py-2 rounded text-center transition-all shadow"
                  >
                    IGNITE SECTOR FIRE FRONT
                  </button>
                )}

                {/* Recharts history */}
                <div className="flex-1 min-h-[160px]">
                  <h4 className="text-[9px] font-bold text-on-surface-variant uppercase mb-2">Classification Prediction History</h4>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={selectedNodeHistory}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#272b29" opacity={0.2} />
                      <XAxis dataKey="time" stroke="#89938d" fontSize={8} tickLine={false} />
                      <YAxis stroke="#89938d" fontSize={8} tickLine={false} domain={[0, 100]} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#1d201e',
                          borderColor: '#404944',
                          fontSize: '8px',
                          color: '#e1e3e0'
                        }}
                      />
                      <Line type="monotone" dataKey="Risk Score" stroke="#ef4444" strokeWidth={1.5} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ) : (
              <div className="flex-1 flex items-center justify-center text-on-surface-variant font-mono text-[10px]">
                Click any sensor node on the map to inspect telemetry channels.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
