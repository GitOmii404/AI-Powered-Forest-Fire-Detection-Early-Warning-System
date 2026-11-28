import React, { useState, useEffect } from 'react';
import { getAlerts, acknowledgeAlert } from '../services/api';
import { useWebSocket } from '../context/WebSocketContext';
import { AlertOctagon, CheckCheck, Clock, ShieldCheck, RefreshCw } from 'lucide-react';

export default function AlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('ALL'); // ALL, PENDING, ACKNOWLEDGED
  const [actionLoading, setActionLoading] = useState(null);
  const { alertFeed } = useWebSocket() || {};

  const fetchAlerts = async () => {
    try {
      setLoading(true);
      const res = await getAlerts();
      setAlerts(res.data || []);
    } catch (err) {
      console.error('[ALERTS-PAGE] Failed to fetch alerts:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [alertFeed]);

  const handleAcknowledge = async (alertId) => {
    try {
      setActionLoading(alertId);
      await acknowledgeAlert(alertId, 'Duty Officer');
      setAlerts(prev => prev.map(a => (
        a.id === alertId
          ? {
              ...a,
              is_acknowledged: true,
              acknowledged_by: 'Duty Officer',
              acknowledged_at: new Date().toISOString()
            }
          : a
      )));
    } catch (err) {
      console.error('[ALERTS-PAGE] Failed to acknowledge alert:', err);
    } finally {
      setActionLoading(null);
    }
  };

  const filteredAlerts = alerts.filter(alert => {
    if (filter === 'PENDING') return !alert.is_acknowledged;
    if (filter === 'ACKNOWLEDGED') return alert.is_acknowledged;
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-surface-container border border-outline-variant p-6 rounded-xl">
        <div>
          <span className="font-mono text-xs text-primary font-bold">MONITORING ARCHIVES</span>
          <h2 className="text-2xl font-bold font-mono mt-1">ALERTS LOG & INCIDENT ARCHIVES</h2>
          <p className="text-sm text-on-surface-variant">
            Live delivery tracking, multi-tier escalation, and operator acknowledgement
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchAlerts}
            className="flex items-center gap-1.5 bg-surface-container-high hover:bg-surface-bright px-4 py-2 border border-outline-variant rounded font-mono text-xs text-on-surface transition-all"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            REFRESH
          </button>
        </div>
      </div>

      {/* Filter and Table Card */}
      <div className="bg-surface-container border border-outline-variant rounded-xl overflow-hidden">
        {/* Filter bar */}
        <div className="flex justify-between items-center px-6 py-4 border-b border-outline-variant/30 bg-surface-container-low">
          <div className="flex gap-2">
            {[
              { key: 'ALL', label: 'ALL ALERTS' },
              { key: 'PENDING', label: 'PENDING ACK' },
              { key: 'ACKNOWLEDGED', label: 'ACKNOWLEDGED' }
            ].map(({ key, label }) => (
              <button
                key={key}
                onClick={() => setFilter(key)}
                className={`px-3 py-1.5 rounded text-xs font-mono border transition-all ${
                  filter === key
                    ? 'bg-primary/10 text-primary border-primary'
                    : 'bg-transparent border-transparent text-on-surface-variant hover:text-on-surface'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <span className="text-xs font-mono text-on-surface-variant">
            {filteredAlerts.length} Incident(s) Recorded
          </span>
        </div>

        {/* Alerts Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs border-collapse">
            <thead>
              <tr className="bg-surface-container-high border-b border-outline-variant/30 text-on-surface-variant">
                <th className="p-4">INCIDENT ID</th>
                <th className="p-4">TIMESTAMP</th>
                <th className="p-4">NODE SOURCE</th>
                <th className="p-4">SEVERITY</th>
                <th className="p-4">DESCRIPTION</th>
                <th className="p-4">ACKNOWLEDGEMENT</th>
                <th className="p-4 text-right">ACTION</th>
              </tr>
            </thead>
            <tbody>
              {filteredAlerts.length === 0 ? (
                <tr>
                  <td colSpan="7" className="p-8 text-center text-on-surface-variant">
                    No incident records matching the selected filter.
                  </td>
                </tr>
              ) : (
                filteredAlerts.map((alert) => (
                  <tr key={alert.id} className="border-b border-outline-variant/10 hover:bg-surface-container-high/50">
                    <td className="p-4 font-bold text-on-surface">ALR-{alert.id}</td>
                    <td className="p-4 text-on-surface-variant">
                      {new Date(alert.created_at).toLocaleString()}
                    </td>
                    <td className="p-4 text-primary font-bold">{alert.node_id}</td>
                    <td className="p-4">
                      <span className={`px-2 py-0.5 rounded font-bold ${
                        alert.severity === 'CRITICAL' || alert.severity === 'Extreme'
                          ? 'bg-red-950 text-red-400 border border-red-800'
                          : alert.severity === 'WARNING' || alert.severity === 'High'
                          ? 'bg-amber-950 text-amber-400 border border-amber-800'
                          : 'bg-blue-950 text-blue-400 border border-blue-800'
                      }`}>
                        {alert.severity}
                      </span>
                    </td>
                    <td className="p-4 text-on-surface max-w-xs truncate">{alert.message}</td>
                    <td className="p-4">
                      {alert.is_acknowledged ? (
                        <span className="text-emerald-400 flex items-center gap-1">
                          <CheckCheck className="w-3.5 h-3.5" />
                          Acked by {alert.acknowledged_by || 'Operator'}
                        </span>
                      ) : (
                        <span className="text-amber-400 flex items-center gap-1 animate-pulse">
                          <AlertOctagon className="w-3.5 h-3.5" />
                          Pending Ack
                        </span>
                      )}
                    </td>
                    <td className="p-4 text-right">
                      {!alert.is_acknowledged ? (
                        <button
                          onClick={() => handleAcknowledge(alert.id)}
                          disabled={actionLoading === alert.id}
                          className="bg-primary/20 hover:bg-primary/40 text-primary border border-primary/40 px-3 py-1 rounded font-mono text-[10px] font-bold active:scale-95 duration-100 transition-all"
                        >
                          {actionLoading === alert.id ? 'ACKING...' : 'ACKNOWLEDGE'}
                        </button>
                      ) : (
                        <span className="text-on-surface-variant text-[10px] flex items-center justify-end gap-1">
                          <ShieldCheck className="w-3 h-3 text-emerald-400" /> Escalation Halted
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
