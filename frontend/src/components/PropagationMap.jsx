import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Flame, Compass, HelpCircle } from 'lucide-react';
import { getPropagationHistory } from '../services/api';

export default function PropagationMap({ nodes }) {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  const MAX_X = 30;
  const MAX_Y = 30;

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const res = await getPropagationHistory();
        setHistory(res.data);
      } catch (e) {
        console.error('Failed to load propagation history:', e);
      } finally {
        setLoading(false);
      }
    };
    fetchHistory();
    // Poll for propagation updates every 5 seconds
    const interval = setInterval(fetchHistory, 5000);
    return () => clearInterval(interval);
  }, []);

  // Helper to lookup coordinates of a node by ID
  const getNodeCoord = (id) => {
    const node = nodes.find(n => n.id === id);
    if (node) {
      return {
        x: Math.min(Math.max((node.x / MAX_X) * 100, 5), 95),
        y: Math.min(Math.max((1 - (node.y / MAX_Y)) * 100, 5), 95) // Invert Y for SVG coordinates
      };
    }
    return null;
  };

  return (
    <div className="glass-card p-5 flex flex-col md:flex-row gap-5 h-[400px]">
      {/* 2D Canvas */}
      <div className="flex-1 flex flex-col min-h-0">
        <div className="mb-3">
          <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Propagation Vector Flow</h3>
          <p className="text-[10px] text-on-surface-variant font-mono">Live fire front trajectory mapping</p>
        </div>

        <div className="flex-1 relative bg-surface-container-lowest/50 border border-outline-variant/30 rounded-xl overflow-hidden topo-bg">
          <svg viewBox="0 0 100 100" className="absolute inset-0 w-full h-full select-none pointer-events-none">
            {/* Draw active propagation vector flows */}
            {history.slice(0, 10).map((event, idx) => {
              const start = getNodeCoord(event.source_node_id);
              const end = getNodeCoord(event.target_node_id);
              if (!start || !end) return null;

              return (
                <g key={event.id || idx}>
                  {/* Glowing background line */}
                  <line
                    x1={start.x}
                    y1={start.y}
                    x2={end.x}
                    y2={end.y}
                    stroke="#ef4444"
                    strokeWidth="1.5"
                    strokeOpacity="0.4"
                  />
                  {/* Animated flow dots */}
                  <line
                    x1={start.x}
                    y1={start.y}
                    x2={end.x}
                    y2={end.y}
                    stroke="#f97316"
                    strokeWidth="2"
                    strokeDasharray="4 6"
                    strokeDashoffset={10 + idx * 5}
                    className="animate-[dash_10s_linear_infinite]"
                  />
                </g>
              );
            })}
          </svg>

          {/* Node overlays */}
          {nodes.map(node => {
            const coord = getNodeCoord(node.id);
            if (!coord) return null;

            return (
              <div
                key={node.id}
                className="absolute transform -translate-x-1/2 -translate-y-1/2 flex flex-col items-center select-none"
                style={{ left: `${coord.x}%`, top: `${coord.y}%` }}
              >
                <div className={`w-3.5 h-3.5 rounded-full border border-black/30 flex items-center justify-center ${
                  node.fuzzy_risk === 'Extreme' ? 'bg-red-600 animate-pulse' :
                  node.fuzzy_risk === 'High' ? 'bg-orange-500' :
                  node.fuzzy_risk === 'Medium' ? 'bg-amber-400' :
                  'bg-emerald-500/25 border-emerald-500/30'
                }`}>
                  {node.fuzzy_risk === 'Extreme' && <Flame className="w-2.5 h-2.5 text-white" />}
                </div>
                <span className="text-[7px] font-bold text-on-surface-variant font-mono bg-black/40 px-1 rounded mt-0.5">
                  {node.id.replace('node-', '')}
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Timeline List */}
      <div className="w-full md:w-64 flex flex-col border-t md:border-t-0 md:border-l border-outline-variant/20 pt-4 md:pt-0 md:pl-4 min-h-0">
        <h4 className="text-xs font-bold text-on-surface uppercase tracking-wider mb-2 flex items-center gap-1.5">
          <Flame className="w-4 h-4 text-red-500" />
          Spread Events ({history.length})
        </h4>

        <div className="flex-1 overflow-y-auto space-y-2 pr-1 font-mono text-[9px] scrollbar-thin">
          {loading ? (
            <div className="text-on-surface-variant opacity-60 text-center py-4">Syncing vector history...</div>
          ) : history.length === 0 ? (
            <div className="text-on-surface-variant opacity-60 text-center py-4">No active propagation events.</div>
          ) : (
            history.map((event) => (
              <div
                key={event.id}
                className="p-2.5 bg-surface-container-high/45 border border-outline-variant/30 rounded flex flex-col gap-1 hover:bg-surface-container-high/70 transition-colors"
              >
                <div className="flex justify-between items-center text-red-400 font-bold">
                  <span>{event.source_node_id} → {event.target_node_id}</span>
                  <span>Spread Idx: {event.spread_index?.toFixed(1)}</span>
                </div>
                <div className="text-on-surface-variant flex justify-between">
                  <span className="flex items-center gap-0.5">
                    <Compass className="w-3 h-3" />
                    Wind: {event.wind_speed?.toFixed(0)}km/h @ {event.wind_direction?.toFixed(0)}°
                  </span>
                  <span>Dist: {event.distance?.toFixed(1)}m</span>
                </div>
                <div className="text-[8px] text-on-surface-variant/70 text-right">
                  {new Date(event.created_at).toLocaleTimeString()}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
