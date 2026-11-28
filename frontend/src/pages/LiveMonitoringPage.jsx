import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useWebSocket } from '../context/WebSocketContext';
import RiskGauge from '../components/RiskGauge';
import LiveChart from '../components/LiveChart';
import { Battery, ShieldAlert, Cpu, CheckCircle, ChevronRight, CornerDownRight } from 'lucide-react';

export default function LiveMonitoringPage() {
  const { nodeDataMap, messageHistory } = useWebSocket();
  const { nodeId: paramNodeId } = useParams();
  const navigate = useNavigate();

  const nodes = Object.values(nodeDataMap);
  
  // Default to first active node if no ID in URL
  const [selectedId, setSelectedId] = useState(paramNodeId || '');

  useEffect(() => {
    if (nodes.length > 0 && !selectedId) {
      setSelectedId(nodes[0].id);
    }
  }, [nodes, selectedId]);

  // Sync state if url param changes
  useEffect(() => {
    if (paramNodeId) {
      setSelectedId(paramNodeId);
    }
  }, [paramNodeId]);

  const handleNodeChange = (e) => {
    const id = e.target.value;
    setSelectedId(id);
    navigate(`/monitoring`); // Clean route
  };

  const selectedNode = nodeDataMap[selectedId] || nodes.find(n => n.id === selectedId);
  
  const filteredHistory = messageHistory.map(m => {
    if (m.type === 'telemetry_update' && Array.isArray(m.nodes)) {
      const node = m.nodes.find(n => n.id === selectedId);
      if (!node) return null;
      return {
        ...node,
        _receivedAt: m._receivedAt
      };
    }
    if (m.node_id === selectedId) {
      return m;
    }
    return null;
  }).filter(Boolean);

  // Stage verdict calculations based on active node state
  const getPipelineVerdicts = () => {
    if (!selectedNode) return { s1: 'WAITING', s2: 'WAITING', s3: 'WAITING', color: 'text-on-surface-variant' };

    const status = selectedNode.prevention_status || 'SAFE';
    const risk = selectedNode.fuzzy_risk || 'Low';

    let s1 = 'PASS (Nominal)';
    let s2 = 'SKIPPED (Nominal)';
    let s3 = 'LOW RISK';

    if (status === 'SUSPECT') {
      s1 = 'SUSPECT DETECTED';
      s2 = risk !== 'Low' ? 'DETECTED (EDTA Fire)' : 'CLEAR';
      s3 = `${risk.toUpperCase()} RISK`;
    } else if (status === 'WARNING') {
      s1 = 'WARNING TRIGGERED';
      s2 = 'SUSPECT BYPASS (Warning Escalation)';
      s3 = `${risk.toUpperCase()} RISK`;
    }

    return { s1, s2, s3 };
  };

  const verdicts = getPipelineVerdicts();

  return (
    <div className="space-y-6">
      {/* Top Selector Tray */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-surface-container/60 border border-outline-variant/30 p-4 rounded-xl">
        <div>
          <h2 className="text-base font-bold text-on-surface">Telemetry Operations Console</h2>
          <p className="text-xs text-on-surface-variant font-mono">Select deployable sensor node to stream channels</p>
        </div>
        <select
          value={selectedId}
          onChange={handleNodeChange}
          className="bg-surface-container-high/60 border border-outline-variant/30 text-on-surface font-mono text-xs px-3 py-2 rounded-lg"
        >
          {nodes.map(n => (
            <option key={n.id} value={n.id}>
              {n.id} — {n.name}
            </option>
          ))}
        </select>
      </div>

      {!selectedNode ? (
        <div className="p-12 text-center border border-dashed border-outline-variant/30 rounded-xl text-on-surface-variant font-mono text-xs">
          Awaiting WSN sensor telemetry broadcasts...
        </div>
      ) : (
        <div className="space-y-6">
          {/* Main layout grid */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Column 1: Details & Gauges */}
            <div className="space-y-6 lg:col-span-1">
              {/* Info panel */}
              <div className="glass-card p-5 space-y-4 font-mono text-xs">
                <div className="flex justify-between items-start border-b border-outline-variant/20 pb-3">
                  <div>
                    <h3 className="text-sm font-bold text-primary">{selectedNode.name}</h3>
                    <span className="text-[10px] text-on-surface-variant">LOC: {selectedNode.x?.toFixed(1)}X, {selectedNode.y?.toFixed(1)}Y</span>
                  </div>
                  <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold border ${
                    selectedNode.fuzzy_risk === 'Extreme' ? 'bg-red-500/20 text-red-400 border-red-500/30' :
                    selectedNode.fuzzy_risk === 'High' ? 'bg-orange-500/20 text-orange-400 border-orange-500/30' :
                    selectedNode.fuzzy_risk === 'Medium' ? 'bg-amber-500/20 text-amber-400 border-amber-400/30' :
                    'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                  }`}>
                    {selectedNode.fuzzy_risk || 'Low'}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-y-3">
                  <div className="text-on-surface-variant">Temperature:</div>
                  <div className="text-right font-bold text-on-surface">{selectedNode.temperature?.toFixed(1)}°C</div>
                  <div className="text-on-surface-variant">Humidity:</div>
                  <div className="text-right font-bold text-on-surface">{selectedNode.humidity?.toFixed(1)}%</div>
                  <div className="text-on-surface-variant">Smoke density:</div>
                  <div className="text-right font-bold text-on-surface">{selectedNode.smoke_ppm?.toFixed(0)} ppm</div>
                  <div className="text-on-surface-variant">Wind channel:</div>
                  <div className="text-right font-bold text-on-surface">{selectedNode.wind_speed?.toFixed(1)} km/h ({selectedNode.wind_direction})</div>
                  <div className="text-on-surface-variant">Battery:</div>
                  <div className="text-right font-bold text-on-surface flex items-center justify-end gap-1.5">
                    <Battery className="w-3.5 h-3.5" />
                    {selectedNode.battery_level}%
                  </div>
                </div>
              </div>

              {/* Gauge */}
              <RiskGauge
                score={selectedNode.fuzzy_risk === 'Extreme' ? 95 : selectedNode.fuzzy_risk === 'High' ? 75 : selectedNode.fuzzy_risk === 'Medium' ? 45 : 12}
                level={selectedNode.fuzzy_risk || 'Low'}
                confidence={selectedNode.confidence || 0.85}
              />
            </div>

            {/* Column 2: Live Charts */}
            <div className="lg:col-span-2 space-y-6">
              <LiveChart data={filteredHistory} title={`Live Channels: ${selectedId}`} />

              {/* Decision Verdict Trail */}
              <div className="glass-card p-5 flex flex-col justify-between">
                <div className="mb-4">
                  <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Detection Pipeline Verdict Trail</h3>
                  <p className="text-[10px] text-on-surface-variant font-mono">Sequential verification status logs</p>
                </div>

                <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 py-2 font-mono text-[10px]">
                  {/* Stage 1 */}
                  <div className="flex-1 bg-surface-container-high/40 p-3.5 border border-outline-variant/30 rounded-lg w-full">
                    <div className="flex items-center gap-2 mb-2">
                      <div className="w-5 h-5 rounded-full bg-primary/20 text-primary flex items-center justify-center font-bold text-[9px]">01</div>
                      <span className="font-bold text-on-surface">FFPA Heuristics</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-on-surface mt-1 pl-7">
                      <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0" />
                      <span>{verdicts.s1}</span>
                    </div>
                  </div>

                  <ChevronRight className="hidden md:block w-4 h-4 text-on-surface-variant opacity-40 shrink-0" />

                  {/* Stage 2 */}
                  <div className="flex-1 bg-surface-container-high/40 p-3.5 border border-outline-variant/30 rounded-lg w-full">
                    <div className="flex items-center gap-2 mb-2">
                      <div className="w-5 h-5 rounded-full bg-primary/20 text-primary flex items-center justify-center font-bold text-[9px]">02</div>
                      <span className="font-bold text-on-surface">EDTA Verification</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-on-surface mt-1 pl-7">
                      <Cpu className="w-4 h-4 text-blue-400 shrink-0" />
                      <span>{verdicts.s2}</span>
                    </div>
                  </div>

                  <ChevronRight className="hidden md:block w-4 h-4 text-on-surface-variant opacity-40 shrink-0" />

                  {/* Stage 3 */}
                  <div className="flex-1 bg-surface-container-high/40 p-3.5 border border-outline-variant/30 rounded-lg w-full">
                    <div className="flex items-center gap-2 mb-2">
                      <div className="w-5 h-5 rounded-full bg-primary/20 text-primary flex items-center justify-center font-bold text-[9px]">03</div>
                      <span className="font-bold text-on-surface">Fuzzy risk Verdict</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-on-surface mt-1 pl-7">
                      <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
                      <span className="font-bold">{verdicts.s3}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
