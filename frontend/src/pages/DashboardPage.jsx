import React from 'react';
import { motion } from 'framer-motion';
import { ShieldCheck, Flame, AlertCircle, RefreshCw } from 'lucide-react';
import { useWebSocket } from '../context/WebSocketContext';
import StatCard from '../components/StatCard';
import LiveChart from '../components/LiveChart';
import HeatmapGrid from '../components/HeatmapGrid';
import AlertFeed from '../components/AlertFeed';
import NodeCard from '../components/NodeCard';
import { useNavigate } from 'react-router-dom';

export default function DashboardPage() {
  const { nodeDataMap, messageHistory, alertFeed } = useWebSocket();
  const navigate = useNavigate();

  const nodes = Object.values(nodeDataMap);

  // Map telemetry history into network averages for the dashboard chart
  const avgChartData = messageHistory.map(m => {
    if (m.type === 'telemetry_update' && Array.isArray(m.nodes)) {
      const total = m.nodes.length;
      const avgTemp = total > 0 ? m.nodes.reduce((sum, n) => sum + (n.temperature || 0), 0) / total : 0;
      const avgHum = total > 0 ? m.nodes.reduce((sum, n) => sum + (n.humidity || 0), 0) / total : 0;
      const avgSmoke = total > 0 ? m.nodes.reduce((sum, n) => sum + (n.smoke_ppm || 0), 0) / total : 0;
      const avgWind = total > 0 ? m.nodes.reduce((sum, n) => sum + (n.wind_speed || 0), 0) / total : 0;
      return {
        _receivedAt: m._receivedAt,
        temperature: avgTemp,
        humidity: avgHum,
        smoke_ppm: avgSmoke,
        wind_speed: avgWind
      };
    }
    return m;
  });

  // Derive stats
  const totalNodes = nodes.length;
  const activeAlertsCount = alertFeed.filter(a => a.severity === 'Extreme' || a.severity === 'High').length;

  const avgTemp = totalNodes > 0
    ? nodes.reduce((sum, n) => sum + (n.temperature || 0), 0) / totalNodes
    : 0;

  // Determine overall system risk
  const getSystemRisk = () => {
    if (nodes.some(n => n.fuzzy_risk === 'Extreme')) return { level: 'EXTREME RISK', status: 'critical', icon: AlertCircle };
    if (nodes.some(n => n.fuzzy_risk === 'High')) return { level: 'HIGH RISK', status: 'critical', icon: Flame };
    if (nodes.some(n => n.fuzzy_risk === 'Medium')) return { level: 'MODERATE RISK', status: 'warning', icon: AlertCircle };
    return { level: 'LOW RISK', status: 'safe', icon: ShieldCheck };
  };

  const systemRisk = getSystemRisk();

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-xl font-bold text-on-surface">System Overview</h2>
          <p className="text-xs text-on-surface-variant font-mono">Vigilance Active — Monitoring deployable sensor grid</p>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Active Nodes"
          value={totalNodes > 0 ? `${totalNodes} / ${totalNodes}` : '0 / 0'}
          icon={RefreshCw}
          status="safe"
          trend="100% online"
          trendType="down"
        />
        <StatCard
          label="Overall Risk"
          value={systemRisk.level}
          icon={systemRisk.icon}
          status={systemRisk.status}
          trend={totalNodes > 0 ? "Grid Evaluated" : "Waiting for WSN"}
        />
        <StatCard
          label="Avg Temperature"
          value={totalNodes > 0 ? `${avgTemp.toFixed(1)} °C` : '--'}
          status={avgTemp > 45 ? 'critical' : avgTemp > 32 ? 'warning' : 'safe'}
          trend={totalNodes > 0 ? "Live telemetry" : ""}
        />
        <StatCard
          label="Critical Alerts"
          value={`${activeAlertsCount} ACTIVE`}
          icon={AlertCircle}
          status={activeAlertsCount > 0 ? 'critical' : 'safe'}
          trend="Auto-updating feed"
        />
      </div>

      {/* Charts & Map Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left column: Live chart & coordinate heatmap */}
        <div className="lg:col-span-8 space-y-6">
          <LiveChart data={avgChartData} title="Sensor Network Live Telemetry" />
          <HeatmapGrid nodes={nodes} onSelectNode={(id) => navigate(`/node/${id}`)} />
        </div>

        {/* Right column: Real-time Alert feed */}
        <div className="lg:col-span-4 flex flex-col h-full">
          <AlertFeed alerts={alertFeed} />
        </div>
      </div>

      {/* Node status overview grid */}
      <div className="space-y-3">
        <div>
          <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider font-mono">Deployable Node Roster</h3>
          <p className="text-[10px] text-on-surface-variant font-mono">Grid status and real-time telemetry metrics</p>
        </div>
        {nodes.length === 0 ? (
          <div className="p-8 text-center border border-dashed border-outline-variant/30 rounded-xl text-on-surface-variant font-mono text-xs">
            Awaiting first telemetry broadcast from simulated sensor nodes...
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            {nodes.map(node => (
              <NodeCard
                key={node.id}
                node={node}
                onClick={() => navigate(`/node/${node.id}`)}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
