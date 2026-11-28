import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Bell, Sun, Moon, Flame, Wifi, WifiOff, ChevronDown } from 'lucide-react';
import { useWebSocket } from '../context/WebSocketContext';
import { useTheme } from '../context/ThemeContext';
import { setScenario } from '../services/api';

const SCENARIOS = [
  'Normal', 'Heat Wave', 'Dry Weather', 'Smoke Build-up',
  'Fire Ignition', 'Heavy Rain', 'Strong Wind',
];

export default function Navbar() {
  const { isConnected, alertFeed } = useWebSocket();
  const { isDark, toggleTheme } = useTheme();
  const [scenarioOpen, setScenarioOpen] = useState(false);
  const [activeScenario, setActiveScenario] = useState('Normal');
  const unreadAlerts = alertFeed.filter(a => a.severity === 'Extreme' || a.severity === 'High').length;

  const handleScenarioChange = async (scenario) => {
    try {
      await setScenario(scenario);
      setActiveScenario(scenario);
    } catch (e) {
      console.error('Failed to set scenario:', e);
    }
    setScenarioOpen(false);
  };

  return (
    <header className="h-14 bg-surface-container/90 backdrop-blur-xl border-b border-outline-variant/40 flex items-center justify-between px-6 z-30 sticky top-0">
      {/* Left: Page context */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2">
          {isConnected ? (
            <Wifi className="w-4 h-4 text-emerald-400" />
          ) : (
            <WifiOff className="w-4 h-4 text-red-400 animate-pulse" />
          )}
          <span className={`text-xs font-mono ${isConnected ? 'text-emerald-400' : 'text-red-400'}`}>
            {isConnected ? 'LIVE' : 'OFFLINE'}
          </span>
        </div>
        <div className="h-4 w-px bg-outline-variant/40" />
        {/* Scenario Selector */}
        <div className="relative">
          <button
            onClick={() => setScenarioOpen(!scenarioOpen)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-container-high/60 border border-outline-variant/30 text-sm text-on-surface hover:bg-surface-container-high transition-colors"
          >
            <span className="text-on-surface-variant text-xs">Scenario:</span>
            <span className="font-medium text-xs">{activeScenario}</span>
            <ChevronDown className={`w-3.5 h-3.5 text-on-surface-variant transition-transform ${scenarioOpen ? 'rotate-180' : ''}`} />
          </button>
          <AnimatePresence>
            {scenarioOpen && (
              <motion.div
                initial={{ opacity: 0, y: -8, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -8, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="absolute top-full mt-1 left-0 w-48 bg-surface-container-high border border-outline-variant/40 rounded-lg shadow-xl shadow-black/30 py-1 z-50"
              >
                {SCENARIOS.map(s => (
                  <button
                    key={s}
                    onClick={() => handleScenarioChange(s)}
                    className={`w-full text-left px-4 py-2 text-xs hover:bg-surface-container transition-colors ${
                      s === activeScenario ? 'text-primary bg-primary/10' : 'text-on-surface'
                    } ${s === 'Fire Ignition' ? 'text-red-400' : ''}`}
                  >
                    {s}
                  </button>
                ))}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* Right: Actions */}
      <div className="flex items-center gap-2">
        {/* Simulate Fire Event */}
        <button
          onClick={() => handleScenarioChange('Fire Ignition')}
          className="hidden md:flex items-center gap-2 bg-red-600/90 hover:bg-red-600 text-white text-xs font-semibold px-4 py-2 rounded-lg glow-red active:scale-95 duration-150 transition-all"
        >
          <Flame className="w-3.5 h-3.5" />
          Simulate Fire
        </button>

        {/* Notifications */}
        <button className="relative p-2 text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high rounded-lg transition-colors">
          <Bell className="w-4.5 h-4.5" />
          {unreadAlerts > 0 && (
            <motion.span
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              className="absolute -top-0.5 -right-0.5 w-4 h-4 bg-red-500 rounded-full text-[9px] font-bold text-white flex items-center justify-center"
            >
              {unreadAlerts > 9 ? '9+' : unreadAlerts}
            </motion.span>
          )}
        </button>

        {/* Dark Mode Toggle */}
        <button
          onClick={toggleTheme}
          className="p-2 text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high rounded-lg transition-colors"
          aria-label="Toggle theme"
        >
          {isDark ? <Sun className="w-4.5 h-4.5" /> : <Moon className="w-4.5 h-4.5" />}
        </button>
      </div>
    </header>
  );
}
