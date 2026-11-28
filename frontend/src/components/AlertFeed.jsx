import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Flame, AlertOctagon, AlertTriangle, Info, Clock, CheckCheck } from 'lucide-react';
import { useWebSocket } from '../context/WebSocketContext';

export default function AlertFeed({ alerts = [] }) {
  const { acknowledgeAlertHandler } = useWebSocket() || {};

  const getSeverityStyles = (severity) => {
    switch (severity) {
      case 'Extreme':
      case 'CRITICAL':
        return {
          icon: AlertOctagon,
          bg: 'bg-red-950/45 border-red-500/30',
          text: 'text-red-400',
          indicator: 'bg-red-500'
        };
      case 'High':
      case 'WARNING':
        return {
          icon: Flame,
          bg: 'bg-orange-950/45 border-orange-500/30',
          text: 'text-orange-400',
          indicator: 'bg-orange-500'
        };
      case 'Medium':
        return {
          icon: AlertTriangle,
          bg: 'bg-amber-950/45 border-amber-500/30',
          text: 'text-amber-400',
          indicator: 'bg-amber-400'
        };
      default:
        return {
          icon: Info,
          bg: 'bg-surface-container-high/40 border-outline-variant/30',
          text: 'text-on-surface-variant',
          indicator: 'bg-emerald-500'
        };
    }
  };

  const formatTime = (isoString) => {
    if (!isoString) return 'Just now';
    try {
      const date = new Date(isoString);
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    } catch {
      return 'Just now';
    }
  };

  return (
    <div className="glass-card p-5 flex flex-col h-[400px]">
      <div className="mb-4 flex justify-between items-center">
        <div>
          <h3 className="text-base font-bold text-on-surface">Live Alerts Log</h3>
          <p className="text-xs text-on-surface-variant">Real-time threat level logs & delivery escalation</p>
        </div>
        <div className="text-[10px] font-mono text-primary bg-primary/10 border border-primary/20 px-2.5 py-1 rounded">
          {alerts.filter(a => !a.is_acknowledged).length} Pending
        </div>
      </div>

      <div className="flex-1 overflow-y-auto pr-1 space-y-2.5 scrollbar-thin">
        <AnimatePresence initial={false}>
          {alerts.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs font-mono text-on-surface-variant bg-surface-container-low/20 rounded-lg border border-dashed border-outline-variant/20">
              No active anomalies reported. Network is nominal.
            </div>
          ) : (
            alerts.map((alert) => {
              const styles = getSeverityStyles(alert.severity);
              const IconComponent = styles.icon;
              return (
                <motion.div
                  key={alert.id}
                  initial={{ opacity: 0, x: 20 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -20 }}
                  transition={{ duration: 0.3 }}
                  className={`p-3.5 border rounded-lg flex gap-3 items-start font-mono text-xs ${styles.bg}`}
                >
                  <div className="mt-0.5 relative flex items-center justify-center">
                    <span className={`w-1.5 h-1.5 rounded-full absolute ${styles.indicator} animate-ping`} />
                    <IconComponent className={`w-4.5 h-4.5 relative ${styles.text}`} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex justify-between items-start gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-on-surface truncate">{alert.node_id}</span>
                        {alert.is_acknowledged ? (
                          <span className="px-1.5 py-0.2 rounded text-[8px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 flex items-center gap-0.5">
                            <CheckCheck className="w-2.5 h-2.5" /> ACKED
                          </span>
                        ) : (
                          <span className="px-1.5 py-0.2 rounded text-[8px] font-bold bg-amber-500/20 text-amber-400 border border-amber-500/30">
                            UNACKED
                          </span>
                        )}
                      </div>
                      <span className="text-[10px] text-on-surface-variant flex items-center gap-1 shrink-0">
                        <Clock className="w-3 h-3" />
                        {formatTime(alert.timestamp)}
                      </span>
                    </div>

                    <p className="text-[11px] text-on-surface mt-1 leading-relaxed">
                      {alert.message}
                    </p>

                    <div className="flex justify-between items-center mt-2.5 text-[10px] text-on-surface-variant">
                      <div className="flex items-center gap-3">
                        <span>Temp: {alert.temperature?.toFixed(1) ?? '--'}°C</span>
                        <span>Smoke: {alert.smoke_ppm?.toFixed(0) ?? '--'} ppm</span>
                      </div>
                      {!alert.is_acknowledged && acknowledgeAlertHandler && (
                        <button
                          onClick={() => acknowledgeAlertHandler(alert.id)}
                          className="bg-primary/20 hover:bg-primary/40 text-primary border border-primary/30 px-2 py-0.5 rounded font-bold text-[9px] transition-all"
                        >
                          ACKNOWLEDGE
                        </button>
                      )}
                    </div>
                  </div>
                </motion.div>
              );
            })
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
