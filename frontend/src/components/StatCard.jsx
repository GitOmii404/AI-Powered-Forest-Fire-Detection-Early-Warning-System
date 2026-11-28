import React from 'react';
import { motion } from 'framer-motion';

export default function StatCard({ label, value, icon: Icon, trend, trendType = 'neutral', status = 'normal' }) {
  const getBorderColor = () => {
    switch (status) {
      case 'critical': return 'border-l-4 border-l-red-500';
      case 'warning': return 'border-l-4 border-l-amber-500';
      case 'safe': return 'border-l-4 border-l-emerald-500';
      default: return 'border-l-4 border-l-outline-variant';
    }
  };

  const getTrendColor = () => {
    if (trendType === 'up') return 'text-red-400';
    if (trendType === 'down') return 'text-emerald-400';
    return 'text-on-surface-variant';
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className={`glass-card p-5 flex flex-col justify-between min-h-[120px] ${getBorderColor()}`}
    >
      <div className="flex justify-between items-start">
        <div>
          <p className="text-xs font-medium text-on-surface-variant uppercase tracking-wider">{label}</p>
          <h3 className="text-2xl font-bold mt-1 text-on-surface tracking-tight">{value}</h3>
        </div>
        {Icon && (
          <div className="p-2.5 rounded-lg bg-surface-container-high/60 border border-outline-variant/30 text-primary">
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
      {trend && (
        <div className="flex items-center gap-1.5 mt-3 text-xs">
          <span className={`font-semibold ${getTrendColor()}`}>{trend}</span>
          <span className="text-on-surface-variant">vs last interval</span>
        </div>
      )}
    </motion.div>
  );
}
