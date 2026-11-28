import React, { useState, useEffect } from 'react';
import { getAlerts, updateAlert } from '../services/api';
import { Search, ShieldAlert, CheckCircle, Clock, AlertOctagon, Download } from 'lucide-react';

export default function HistoryPage() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [severityFilter, setSeverityFilter] = useState('ALL');

  const fetchAlerts = async () => {
    try {
      const res = await getAlerts();
      setAlerts(res.data);
    } catch (e) {
      console.error('Failed to load alert history:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, []);

  const handleResolve = async (id, currentStatus) => {
    try {
      await updateAlert(id, { is_resolved: !currentStatus });
      // Update state locally
      setAlerts(prev => prev.map(a => a.id === id ? { ...a, is_resolved: !currentStatus, resolved_at: !currentStatus ? new Date().toISOString() : null } : a));
    } catch (e) {
      console.error('Failed to resolve alert:', e);
    }
  };

  // Filtering
  const filteredAlerts = alerts.filter(alert => {
    const matchesSearch = alert.node_id.toLowerCase().includes(searchQuery.toLowerCase()) || 
                          (alert.message && alert.message.toLowerCase().includes(searchQuery.toLowerCase()));
    
    const matchesSeverity = severityFilter === 'ALL' || 
                            alert.severity?.toUpperCase() === severityFilter;

    return matchesSearch && matchesSeverity;
  });

  const getSeverityBadge = (severity) => {
    switch (severity) {
      case 'Extreme': return 'bg-red-500/25 text-red-400 border-red-500/30';
      case 'High': return 'bg-orange-500/25 text-orange-400 border-orange-500/30';
      case 'Medium': return 'bg-amber-500/25 text-amber-400 border-amber-500/30';
      default: return 'bg-emerald-500/20 text-emerald-400 border-emerald-500/20';
    }
  };

  const handleExport = () => {
    // Basic CSV generator
    const headers = ['Timestamp', 'Node ID', 'Severity', 'Message', 'Status'];
    const rows = filteredAlerts.map(a => [
      a.created_at || a.timestamp,
      a.node_id,
      a.severity,
      a.message?.replace(/,/g, ' '),
      a.is_resolved ? 'RESOLVED' : 'ACTIVE'
    ]);
    const csvContent = "data:text/csv;charset=utf-8," 
      + [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `ignis_alerts_export_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="space-y-6">
      {/* Header Info */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-xl font-bold text-on-surface">System Alert Logs</h2>
          <p className="text-xs text-on-surface-variant font-mono">Historical records of telemetry anomalies and risk events</p>
        </div>
        <button
          onClick={handleExport}
          className="flex items-center gap-1.5 bg-surface-container-high border border-outline-variant/30 font-mono text-[10px] font-bold px-3 py-1.5 rounded hover:bg-surface-bright text-on-surface transition-colors"
        >
          <Download className="w-3.5 h-3.5" />
          EXPORT CSV
        </button>
      </div>

      {/* Filter Tray */}
      <div className="flex flex-col sm:flex-row gap-3 bg-surface-container/60 border border-outline-variant/30 p-3 rounded-xl">
        {/* Search bar */}
        <div className="flex-1 relative flex items-center">
          <Search className="w-4 h-4 text-on-surface-variant absolute left-3 pointer-events-none" />
          <input
            type="text"
            placeholder="Search by Node ID or alert details..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-surface-container-low border border-outline-variant/30 rounded-lg text-xs font-mono pl-9 pr-3 py-2 text-on-surface placeholder:text-on-surface-variant/50 focus:outline-none focus:border-primary/50"
          />
        </div>

        {/* Severity selection */}
        <div className="flex gap-1.5 overflow-x-auto font-mono text-[10px]">
          {['ALL', 'EXTREME', 'HIGH', 'MEDIUM', 'LOW'].map(s => (
            <button
              key={s}
              onClick={() => setSeverityFilter(s)}
              className={`px-3 py-2 rounded-lg font-bold border transition-colors ${
                severityFilter === s
                  ? 'bg-primary/20 text-primary border-primary/50'
                  : 'bg-surface-container-high/40 text-on-surface-variant border-outline-variant/20 hover:text-on-surface'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Logs Table */}
      <div className="glass-card overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs font-mono text-on-surface-variant skeleton">
            Loading alert logs...
          </div>
        ) : filteredAlerts.length === 0 ? (
          <div className="p-8 text-center text-xs font-mono text-on-surface-variant">
            No system alert logs matched your current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-[10px] border-collapse">
              <thead>
                <tr className="bg-surface-container-high/50 border-b border-outline-variant/40 text-on-surface-variant font-bold uppercase tracking-wider">
                  <th className="p-3.5">Timestamp (UTC)</th>
                  <th className="p-3.5">Node ID</th>
                  <th className="p-3.5">Risk Level</th>
                  <th className="p-3.5">Alert Details</th>
                  <th className="p-3.5 text-right">Status / Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/15 text-on-surface">
                {filteredAlerts.map(alert => (
                  <tr key={alert.id} className="hover:bg-surface-container-low/20 transition-colors">
                    <td className="p-3.5 whitespace-nowrap text-on-surface-variant">
                      {alert.created_at ? new Date(alert.created_at).toLocaleString() : new Date(alert.timestamp).toLocaleString()}
                    </td>
                    <td className="p-3.5 font-bold text-primary">{alert.node_id}</td>
                    <td className="p-3.5">
                      <span className={`px-2 py-0.5 border rounded-full font-bold uppercase ${getSeverityBadge(alert.severity)}`}>
                        {alert.severity || 'Low'}
                      </span>
                    </td>
                    <td className="p-3.5 max-w-xs truncate" title={alert.message}>{alert.message}</td>
                    <td className="p-3.5 text-right whitespace-nowrap">
                      <button
                        onClick={() => handleResolve(alert.id, alert.is_resolved)}
                        className={`px-3 py-1 rounded.5 font-bold border transition-colors inline-flex items-center gap-1 active:scale-95 ${
                          alert.is_resolved
                            ? 'bg-emerald-950/40 border-emerald-800 text-emerald-400'
                            : 'bg-red-950/40 border-red-800 text-red-400 hover:bg-red-950'
                        }`}
                      >
                        {alert.is_resolved ? (
                          <>
                            <CheckCircle className="w-3.5 h-3.5" />
                            Resolved
                          </>
                        ) : (
                          <>
                            <Clock className="w-3.5 h-3.5" />
                            Active (Resolve)
                          </>
                        )}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
