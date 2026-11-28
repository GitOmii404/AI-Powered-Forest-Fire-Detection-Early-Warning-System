import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertOctagon, X, Mail, MessageSquare, PhoneCall, CheckCircle } from 'lucide-react';
import { useWebSocket } from '../context/WebSocketContext';

export default function AlertPopupModal({ alert, onClose }) {
  const { acknowledgeAlertHandler } = useWebSocket() || {};
  if (!alert) return null;

  const handleAcknowledge = async () => {
    if (acknowledgeAlertHandler && alert.id) {
      await acknowledgeAlertHandler(alert.id, 'Duty Officer');
    }
    onClose();
  };

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.9, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.9, y: 20 }}
          transition={{ type: 'spring', duration: 0.5 }}
          className="relative w-full max-w-md bg-surface-container border-2 border-red-500 rounded-xl shadow-2xl shadow-red-900/20 overflow-hidden font-mono text-xs text-on-surface"
        >
          {/* Pulsing warning indicator header */}
          <div className="bg-red-600/90 text-white p-4 flex items-center gap-3 relative pulse-ring">
            <AlertOctagon className="w-6 h-6 animate-bounce shrink-0" />
            <div>
              <h3 className="font-black text-sm uppercase tracking-wider">CRITICAL EVACUATION ALERT</h3>
              <p className="text-[9px] opacity-90">Immediate emergency procedures initiated</p>
            </div>
            <button
              onClick={onClose}
              className="absolute top-4 right-4 text-white/80 hover:text-white transition-colors"
            >
              <X className="w-4.5 h-4.5" />
            </button>
          </div>

          {/* Alert payload detail */}
          <div className="p-5 space-y-4">
            <div className="bg-surface-container-high/60 border border-outline-variant/30 p-3 rounded-lg space-y-2">
              <div className="flex justify-between items-center text-red-400 font-bold border-b border-outline-variant/15 pb-1 mb-1">
                <span>SECTOR ID: {alert.node_id}</span>
                <span>STATUS: {alert.severity}</span>
              </div>
              <p className="text-[11px] leading-relaxed text-on-surface">
                {alert.message}
              </p>
              <span className="text-[9px] text-on-surface-variant block text-right mt-1.5">
                Timestamp: {new Date(alert.timestamp || alert._receivedAt).toLocaleString()}
              </span>
            </div>

            {/* Notification Integrations Placeholders */}
            <div className="space-y-2.5">
              <h4 className="text-[9px] font-bold text-on-surface-variant uppercase tracking-wider border-b border-outline-variant/10 pb-1">
                Emergency dispatch dispatches
              </h4>
              <div className="grid grid-cols-2 gap-2 text-[9px] text-on-surface-variant">
                <div className="flex items-center gap-1.5 bg-surface-container-high/30 border border-outline-variant/10 p-2 rounded">
                  <Mail className="w-3.5 h-3.5 text-primary" />
                  <div>
                    <span className="text-[8px] block opacity-60">EMAIL</span>
                    <span className="font-bold text-on-surface">SENT (rangers@)</span>
                  </div>
                </div>

                <div className="flex items-center gap-1.5 bg-surface-container-high/30 border border-outline-variant/10 p-2 rounded">
                  <MessageSquare className="w-3.5 h-3.5 text-primary" />
                  <div>
                    <span className="text-[8px] block opacity-60">SMS</span>
                    <span className="font-bold text-on-surface">SENT (HQ dispatch)</span>
                  </div>
                </div>

                <div className="flex items-center gap-1.5 bg-surface-container-high/30 border border-outline-variant/10 p-2 rounded">
                  <MessageSquare className="w-3.5 h-3.5 text-primary" />
                  <div>
                    <span className="text-[8px] block opacity-60">WHATSAPP</span>
                    <span className="font-bold text-on-surface">SENT (Vigilance)</span>
                  </div>
                </div>

                <div className="flex items-center gap-1.5 bg-surface-container-high/30 border border-outline-variant/10 p-2 rounded">
                  <PhoneCall className="w-3.5 h-3.5 text-primary" />
                  <div>
                    <span className="text-[8px] block opacity-60">EMERGENCY</span>
                    <span className="font-bold text-red-400 flex items-center gap-0.5">DISPATCHED</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Acknowledge Button */}
            <button
              onClick={handleAcknowledge}
              className="w-full bg-red-600 hover:bg-red-500 text-white font-bold py-2 rounded text-center transition-all shadow-md mt-2 flex items-center justify-center gap-1.5"
            >
              <CheckCircle className="w-4 h-4" />
              ACKNOWLEDGE SYSTEM ALARM
            </button>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
