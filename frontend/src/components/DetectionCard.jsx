import React from 'react';
import { motion } from 'framer-motion';
import { ShieldAlert, Image, ShieldCheck, Calendar } from 'lucide-react';

export default function DetectionCard({ detection }) {
  const { id, node_id, image_url, has_fire, has_smoke, confidence, created_at } = detection;

  const formatDate = (isoString) => {
    if (!isoString) return '--';
    try {
      const date = new Date(isoString);
      return date.toLocaleString();
    } catch {
      return isoString;
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="glass-card overflow-hidden border border-outline-variant/30 flex flex-col h-full hover:border-primary/30 transition-all duration-300 group"
    >
      {/* Thumbnail */}
      <div className="relative aspect-video bg-surface-container-lowest overflow-hidden">
        {image_url ? (
          <img
            src={image_url}
            alt="AI Camera Analysis Feed"
            className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
            loading="lazy"
          />
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center text-on-surface-variant gap-2">
            <Image className="w-8 h-8 opacity-40" />
            <span className="text-[10px] font-mono">No Image Content</span>
          </div>
        )}

        {/* Labels Overlay */}
        <div className="absolute top-2.5 left-2.5 flex flex-wrap gap-1.5">
          {has_fire && (
            <span className="bg-red-600 text-white font-mono text-[9px] font-bold px-1.5 py-0.5 rounded shadow">
              FIRE DETECTED
            </span>
          )}
          {has_smoke && (
            <span className="bg-amber-500 text-black font-mono text-[9px] font-bold px-1.5 py-0.5 rounded shadow">
              SMOKE
            </span>
          )}
          {!has_fire && !has_smoke && (
            <span className="bg-emerald-600 text-white font-mono text-[9px] font-bold px-1.5 py-0.5 rounded shadow">
              CLEAR
            </span>
          )}
        </div>

        {/* Confidence Overlay */}
        {confidence > 0 && (
          <div className="absolute bottom-2.5 right-2.5 bg-black/60 backdrop-blur px-1.5 py-0.5 rounded text-[10px] font-bold font-mono text-primary">
            Conf: {(confidence * 100).toFixed(0)}%
          </div>
        )}
      </div>

      {/* Info Body */}
      <div className="p-3.5 flex flex-col justify-between flex-1 font-mono text-[10px]">
        <div className="flex justify-between items-center mb-2">
          <span className="text-on-surface-variant">Source Node:</span>
          <span className="font-bold text-primary">{node_id}</span>
        </div>

        <div className="flex justify-between items-center text-on-surface-variant border-t border-outline-variant/15 pt-2 mt-1">
          <div className="flex items-center gap-1">
            <Calendar className="w-3.5 h-3.5" />
            <span>{formatDate(created_at)}</span>
          </div>
          <div>
            {has_fire || has_smoke ? (
              <span className="text-red-400 font-bold flex items-center gap-0.5">
                <ShieldAlert className="w-3.5 h-3.5" />
                VERDICT: RISKY
              </span>
            ) : (
              <span className="text-emerald-400 font-semibold flex items-center gap-0.5">
                <ShieldCheck className="w-3.5 h-3.5" />
                VERDICT: SAFE
              </span>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  );
}
