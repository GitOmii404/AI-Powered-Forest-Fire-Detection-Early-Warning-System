import React, { useState, useEffect } from 'react';
import { getScenario, setScenario } from '../services/api';
import { useWebSocket } from '../context/WebSocketContext';
import { useTheme } from '../context/ThemeContext';
import { Sliders, Shield, Terminal, Settings, Globe, CheckCircle } from 'lucide-react';

const SCENARIOS = [
  'Normal', 'Heat Wave', 'Dry Weather', 'Smoke Build-up',
  'Fire Ignition', 'Heavy Rain', 'Strong Wind',
];

export default function SettingsPage() {
  const { isConnected } = useWebSocket();
  const { isDark, toggleTheme } = useTheme();
  const [activeScenario, setActiveScenario] = useState('Normal');
  const [updating, setUpdating] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');

  useEffect(() => {
    const fetchScenario = async () => {
      try {
        const res = await getScenario();
        setActiveScenario(res.data.scenario);
      } catch (e) {
        console.error('Failed to fetch active scenario:', e);
      }
    };
    fetchScenario();
  }, []);

  const handleScenarioChange = async (scenario) => {
    setUpdating(true);
    setStatusMessage('');
    try {
      await setScenario(scenario);
      setActiveScenario(scenario);
      setStatusMessage(`Scenario successfully updated to ${scenario}`);
    } catch (e) {
      console.error(e);
      setStatusMessage('Error changing simulation scenario.');
    } finally {
      setUpdating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-on-surface">Console Settings</h2>
        <p className="text-xs text-on-surface-variant font-mono">Configure simulation scenarios, view algorithmic parameters, and manage diagnostics</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Side: Scenarios and Themes */}
        <div className="lg:col-span-6 space-y-6">
          {/* Scenario Engine */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-outline-variant/20">
              <Sliders className="w-4.5 h-4.5 text-primary" />
              <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Simulation Engine Controls</h3>
            </div>

            <div className="space-y-3 font-mono text-xs">
              <p className="text-on-surface-variant leading-relaxed">
                Alter environmental parameters dynamically. Changing scenarios alters weather conditions on the Virtual WSN grid.
              </p>
              
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-2">
                {SCENARIOS.map(s => (
                  <button
                    key={s}
                    disabled={updating}
                    onClick={() => handleScenarioChange(s)}
                    className={`px-3 py-2 rounded text-left font-bold border transition-all ${
                      activeScenario === s
                        ? 'bg-primary/20 text-primary border-primary/50'
                        : 'bg-surface-container-high/40 text-on-surface-variant border-outline-variant/20 hover:text-on-surface hover:border-outline-variant/40'
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>

              {statusMessage && (
                <div className="p-2.5 bg-primary/10 border border-primary/20 text-primary rounded flex items-center gap-1.5 mt-2">
                  <CheckCircle className="w-3.5 h-3.5" />
                  <span>{statusMessage}</span>
                </div>
              )}
            </div>
          </div>

          {/* Theme and Preferences */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-outline-variant/20">
              <Globe className="w-4.5 h-4.5 text-primary" />
              <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Interface Customization</h3>
            </div>

            <div className="space-y-4 font-mono text-xs">
              <div className="flex justify-between items-center">
                <div>
                  <h4 className="font-bold text-on-surface">Console Theme</h4>
                  <p className="text-[10px] text-on-surface-variant mt-0.5">Toggle between dark command visualizer and light modes</p>
                </div>
                <button
                  onClick={toggleTheme}
                  className="px-4 py-2 bg-surface-container-high border border-outline-variant/30 text-on-surface font-semibold rounded hover:bg-surface-bright transition-colors"
                >
                  {isDark ? 'LIGHT MODE' : 'DARK MODE'}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right Side: Thresholds and Diagnostics */}
        <div className="lg:col-span-6 space-y-6">
          {/* Algorithmic Thresholds */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-outline-variant/20">
              <Shield className="w-4.5 h-4.5 text-primary" />
              <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">FFPA Algorithmic Parameters</h3>
            </div>

            <div className="space-y-3 font-mono text-[10px] text-on-surface-variant overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-outline-variant/30 font-bold uppercase text-on-surface">
                    <th className="py-2">Metric Channel</th>
                    <th className="py-2">Suspect Bound</th>
                    <th className="py-2">Warning Bound</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant/10 text-on-surface">
                  <tr>
                    <td className="py-2">Temperature (°C)</td>
                    <td className="py-2">32.0°C</td>
                    <td className="py-2">40.0°C</td>
                  </tr>
                  <tr>
                    <td className="py-2">Humidity (%)</td>
                    <td className="py-2">&lt; 25.0%</td>
                    <td className="py-2">&lt; 15.0%</td>
                  </tr>
                  <tr>
                    <td className="py-2">Smoke Density (ppm)</td>
                    <td className="py-2">35.0 ppm</td>
                    <td className="py-2">75.0 ppm</td>
                  </tr>
                  <tr>
                    <td className="py-2">Wind Speed (km/h)</td>
                    <td className="py-2">20.0 km/h</td>
                    <td className="py-2">35.0 km/h</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Diagnostic Stats */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex items-center gap-2 pb-2 border-b border-outline-variant/20">
              <Terminal className="w-4.5 h-4.5 text-primary" />
              <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Diagnostics & Node Status</h3>
            </div>

            <div className="space-y-3 font-mono text-[10px] text-on-surface-variant">
              <div className="flex justify-between">
                <span>WS Connection State:</span>
                <span className={`font-bold ${isConnected ? 'text-emerald-400' : 'text-red-400'}`}>
                  {isConnected ? 'ONLINE / STABLE' : 'DISCONNECTED'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>API Endpoint Gateway:</span>
                <span className="text-on-surface">http://localhost:8000/api/v1</span>
              </div>
              <div className="flex justify-between">
                <span>Decision Logic:</span>
                <span className="text-on-surface">FFPA (Rules) + EDTA (Decision Tree)</span>
              </div>
              <div className="flex justify-between">
                <span>YOLOv11 Model Profile:</span>
                <span className="text-on-surface">yolo11n.pt (Nano Architecture)</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
