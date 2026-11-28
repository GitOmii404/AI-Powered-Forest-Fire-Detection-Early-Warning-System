import React from 'react';
import { motion } from 'framer-motion';

export default function RiskGauge({ score = 0, level = 'Low', confidence = 0 }) {
  // Clamp score
  const clampedScore = Math.min(Math.max(score, 0), 100);

  // Map risk level to color
  const getLevelColor = () => {
    switch (level) {
      case 'Extreme': return 'text-red-500';
      case 'High': return 'text-orange-500';
      case 'Medium': return 'text-amber-400';
      default: return 'text-emerald-400';
    }
  };

  const getLevelBg = () => {
    switch (level) {
      case 'Extreme': return 'bg-red-500/10 border-red-500/20';
      case 'High': return 'bg-orange-500/10 border-orange-500/20';
      case 'Medium': return 'bg-amber-400/10 border-amber-400/20';
      default: return 'bg-emerald-500/10 border-emerald-500/20';
    }
  };

  // Arc calculations
  // R = 50, Center = (60, 60)
  // Arc length = PI * R = 157.08
  const arcLength = 157.08;
  const strokeDashoffset = arcLength - (clampedScore / 100) * arcLength;

  // Needle rotation calculation: 0% is -90deg, 100% is +90deg
  const needleRotation = -90 + (clampedScore / 100) * 180;

  return (
    <div className="glass-card p-5 flex flex-col items-center justify-between min-h-[300px]">
      <div className="text-center w-full">
        <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Fuzzy Danger Score</h3>
        <p className="text-[10px] text-on-surface-variant font-mono">Dynamic multi-sensor evaluation</p>
      </div>

      {/* SVG Semi-Circle Gauge */}
      <div className="relative w-48 h-28 mt-4 overflow-hidden select-none">
        <svg viewBox="0 0 120 70" className="w-full h-full">
          {/* Background Arc */}
          <path
            d="M 10 60 A 50 50 0 0 1 110 60"
            fill="none"
            stroke="#272b29"
            strokeWidth="8"
            strokeLinecap="round"
            opacity="0.5"
          />
          {/* Progress Arc */}
          <motion.path
            d="M 10 60 A 50 50 0 0 1 110 60"
            fill="none"
            stroke="url(#gaugeGradient)"
            strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={arcLength}
            animate={{ strokeDashoffset }}
            transition={{ duration: 0.8, ease: 'easeOut' }}
          />

          {/* Gradients */}
          <defs>
            <linearGradient id="gaugeGradient" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#10b981" />   {/* Emerald */}
              <stop offset="50%" stopColor="#f59e0b" />  {/* Amber */}
              <stop offset="100%" stopColor="#ef4444" /> {/* Red */}
            </linearGradient>
          </defs>

          {/* Center Pin */}
          <circle cx="60" cy="60" r="4" fill="#95d3ba" />

          {/* Needle */}
          <motion.g
            transform-origin="60 60"
            animate={{ rotate: needleRotation }}
            transition={{ duration: 0.8, ease: 'easeOut' }}
          >
            <line
              x1="60"
              y1="60"
              x2="60"
              y2="15"
              stroke="#95d3ba"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
          </motion.g>
        </svg>

        {/* Floating Value */}
        <div className="absolute inset-x-0 bottom-1 flex flex-col items-center">
          <span className="text-3xl font-black font-mono tracking-tight text-on-surface">
            {clampedScore.toFixed(0)}
          </span>
          <span className="text-[9px] font-mono text-on-surface-variant uppercase">Danger Index</span>
        </div>
      </div>

      {/* Stats and verdict */}
      <div className="w-full flex justify-between items-center mt-3 pt-3 border-t border-outline-variant/20 font-mono text-[10px]">
        <div className="flex flex-col">
          <span className="text-on-surface-variant">Verdict Level</span>
          <span className={`text-xs font-bold ${getLevelColor()} uppercase mt-0.5`}>
            {level}
          </span>
        </div>
        <div className="flex flex-col items-end">
          <span className="text-on-surface-variant">Confidence Score</span>
          <span className="text-xs font-bold text-primary mt-0.5">
            {(confidence * 100).toFixed(0)}%
          </span>
        </div>
      </div>
    </div>
  );
}
