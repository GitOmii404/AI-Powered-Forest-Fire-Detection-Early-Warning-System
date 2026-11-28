import React from 'react';
import { motion } from 'framer-motion';
import { Battery, Wind, Droplets, Thermometer, AlertTriangle, ShieldCheck } from 'lucide-react';

export default function NodeCard({ node, isSelected, onClick }) {
  const { id, name, temperature, humidity, smoke_ppm, wind_speed, battery_level, fuzzy_risk } = node;

  const getRiskStyles = () => {
    switch (fuzzy_risk) {
      case 'Extreme':
        return {
          border: 'border-red-500/50 hover:border-red-500',
          badge: 'bg-red-500/20 text-red-400 border-red-500/30',
          glow: 'shadow-red-900/10 shadow-lg',
          pulse: 'pulse-ring'
        };
      case 'High':
        return {
          border: 'border-orange-500/50 hover:border-orange-500',
          badge: 'bg-orange-500/20 text-orange-400 border-orange-500/30',
          glow: 'shadow-orange-950/10 shadow-lg',
          pulse: ''
        };
      case 'Medium':
        return {
          border: 'border-amber-400/50 hover:border-amber-400',
          badge: 'bg-amber-400/20 text-amber-400 border-amber-400/30',
          glow: '',
          pulse: ''
        };
      default:
        return {
          border: 'border-outline-variant/30 hover:border-primary/40',
          badge: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
          glow: '',
          pulse: ''
        };
    }
  };

  const styles = getRiskStyles();

  const getBatteryColor = (level) => {
    if (level < 20) return 'text-red-400';
    if (level < 50) return 'text-amber-400';
    return 'text-emerald-400';
  };

  return (
    <motion.div
      whileHover={{ y: -3 }}
      onClick={onClick}
      className={`glass-card p-4 flex flex-col justify-between cursor-pointer transition-all duration-200 ${
        isSelected ? 'border-primary ring-1 ring-primary/40 bg-surface-container-high/90' : styles.border
      } ${styles.glow} ${styles.pulse}`}
    >
      {/* Header Info */}
      <div className="flex justify-between items-start mb-4">
        <div className="overflow-hidden">
          <span className="text-[10px] font-mono font-bold text-primary tracking-wider uppercase">{id}</span>
          <h4 className="text-xs font-bold text-on-surface truncate mt-0.5" title={name}>{name || 'Deployable Node'}</h4>
        </div>
        <span className={`text-[9px] px-2 py-0.5 rounded-full font-bold border ${styles.badge}`}>
          {fuzzy_risk || 'Low'}
        </span>
      </div>

      {/* Sensor grid layout */}
      <div className="grid grid-cols-2 gap-3 mb-4 text-xs font-mono">
        <div className="flex items-center gap-1.5 text-on-surface-variant">
          <Thermometer className="w-3.5 h-3.5 text-red-400" />
          <span className="text-on-surface font-semibold">{(temperature ?? 0).toFixed(1)}°C</span>
        </div>
        <div className="flex items-center gap-1.5 text-on-surface-variant">
          <Droplets className="w-3.5 h-3.5 text-blue-400" />
          <span className="text-on-surface font-semibold">{(humidity ?? 0).toFixed(1)}%</span>
        </div>
        <div className="flex items-center gap-1.5 text-on-surface-variant">
          <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
          <span className="text-on-surface font-semibold">{(smoke_ppm ?? 0).toFixed(0)} ppm</span>
        </div>
        <div className="flex items-center gap-1.5 text-on-surface-variant">
          <Wind className="w-3.5 h-3.5 text-emerald-400" />
          <span className="text-on-surface font-semibold">{(wind_speed ?? 0).toFixed(1)} km/h</span>
        </div>
      </div>

      {/* Footer Info */}
      <div className="flex justify-between items-center border-t border-outline-variant/20 pt-2.5 mt-1 text-[10px] font-mono">
        <div className="flex items-center gap-1">
          <Battery className={`w-3.5 h-3.5 ${getBatteryColor(battery_level)}`} />
          <span className="text-on-surface-variant font-medium">{battery_level}%</span>
        </div>
        <div className="flex items-center gap-1">
          {fuzzy_risk === 'Extreme' || fuzzy_risk === 'High' ? (
            <span className="flex items-center gap-0.5 text-red-400 font-bold">
              <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />
              EVACUATE
            </span>
          ) : (
            <span className="flex items-center gap-0.5 text-emerald-400 font-medium">
              <ShieldCheck className="w-3 h-3" />
              SECURE
            </span>
          )}
        </div>
      </div>
    </motion.div>
  );
}
