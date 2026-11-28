import React, { useState } from 'react';
import { useParams } from 'react-router-dom';

export default function NodeDetailPage() {
  const { nodeId = 'NODE-01' } = useParams();
  const [thresholds, setThresholds] = useState({
    tempMax: 40,
    humidityMin: 20,
    co2Max: 600,
    smokeMax: 15,
  });

  return (
    <div className="space-y-6">
      {/* Node Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-surface-container border border-outline-variant p-6 rounded-xl">
        <div>
          <span className="font-mono text-xs text-primary font-bold">NODE PROFILE</span>
          <h2 className="text-2xl font-bold font-mono mt-1">{nodeId} - North Ridge Sector</h2>
          <p className="text-sm text-on-surface-variant">Active transmission node with multi-sensor module & camera coverage</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs font-mono bg-surface-container-high px-3 py-1.5 border border-outline-variant rounded">BATTERY: 87%</span>
          <span className="text-xs font-mono bg-green-950 text-green-400 border border-green-800 px-3 py-1.5 rounded">STATUS: SAFE</span>
        </div>
      </div>

      {/* Sensor Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {[
          { label: 'TEMPERATURE', value: '28.4 °C', unit: 'Celsius', threshold: `Max: ${thresholds.tempMax}°C`, icon: 'device_thermostat', color: 'text-primary' },
          { label: 'HUMIDITY', value: '38.2 %', unit: 'Rel Humidity', threshold: `Min: ${thresholds.humidityMin}%`, icon: 'humidity_percentage', color: 'text-primary' },
          { label: 'CO2 CONCENTRATION', value: '412 ppm', unit: 'Carbon Dioxide', threshold: `Max: ${thresholds.co2Max}ppm`, icon: 'co2', color: 'text-primary' },
          { label: 'SMOKE COMPOSITION', value: '2.8 ppm', unit: 'Particulates', threshold: `Max: ${thresholds.smokeMax}ppm`, icon: 'air', color: 'text-primary' },
        ].map((sensor, i) => (
          <div key={i} className="bg-surface-container border border-outline-variant rounded-xl p-4 flex flex-col justify-between">
            <div className="flex justify-between items-start">
              <div>
                <span className="block font-mono text-[10px] text-on-surface-variant tracking-wider">{sensor.label}</span>
                <span className="text-2xl font-bold font-mono mt-1 block">{sensor.value}</span>
              </div>
              <span className={`material-symbols-outlined ${sensor.color} text-2xl`}>{sensor.icon}</span>
            </div>
            <div className="mt-4 pt-2 border-t border-outline-variant/30 flex justify-between items-center text-[10px] font-mono text-on-surface-variant">
              <span>{sensor.unit}</span>
              <span>{sensor.threshold}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Settings & Config Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Threshold Editor */}
        <div className="bg-surface-container border border-outline-variant rounded-xl p-6">
          <h3 className="font-mono text-xs text-primary font-bold mb-4">ALARM THRESHOLDS CONFIGURATION</h3>
          <div className="space-y-4">
            <div>
              <label className="flex justify-between text-xs font-mono text-on-surface mb-2">
                <span>Maximum Temp (°C)</span>
                <span>{thresholds.tempMax}°C</span>
              </label>
              <input 
                type="range" min="10" max="70" 
                value={thresholds.tempMax} 
                onChange={(e) => setThresholds({ ...thresholds, tempMax: parseInt(e.target.value) })}
                className="w-full h-1 bg-surface-container-high rounded-lg appearance-none cursor-pointer accent-primary" 
              />
            </div>
            <div>
              <label className="flex justify-between text-xs font-mono text-on-surface mb-2">
                <span>Minimum Humidity (%)</span>
                <span>{thresholds.humidityMin}%</span>
              </label>
              <input 
                type="range" min="5" max="60" 
                value={thresholds.humidityMin} 
                onChange={(e) => setThresholds({ ...thresholds, humidityMin: parseInt(e.target.value) })}
                className="w-full h-1 bg-surface-container-high rounded-lg appearance-none cursor-pointer accent-primary" 
              />
            </div>
            <div>
              <label className="flex justify-between text-xs font-mono text-on-surface mb-2">
                <span>Maximum CO2 (ppm)</span>
                <span>{thresholds.co2Max} ppm</span>
              </label>
              <input 
                type="range" min="300" max="1500" 
                value={thresholds.co2Max} 
                onChange={(e) => setThresholds({ ...thresholds, co2Max: parseInt(e.target.value) })}
                className="w-full h-1 bg-surface-container-high rounded-lg appearance-none cursor-pointer accent-primary" 
              />
            </div>
          </div>
        </div>

        {/* Node Properties */}
        <div className="bg-surface-container border border-outline-variant rounded-xl p-6">
          <h3 className="font-mono text-xs text-primary font-bold mb-4">NODE CONFIGURATION & DIAGNOSTICS</h3>
          <div className="space-y-3 font-mono text-xs">
            <div className="flex justify-between py-1.5 border-b border-outline-variant/30">
              <span className="text-on-surface-variant">Hardware Model</span>
              <span className="text-on-surface">Virtual Sensor Module v4.2</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-outline-variant/30">
              <span className="text-on-surface-variant">Coordinates</span>
              <span className="text-on-surface">34.0522° N, 118.2437° W</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-outline-variant/30">
              <span className="text-on-surface-variant">Transmission Frequency</span>
              <span className="text-on-surface">Every 10 seconds</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-outline-variant/30">
              <span className="text-on-surface-variant">Simulation Mode</span>
              <span className="text-orange-400">ACTIVE TELEMETRY</span>
            </div>
            <button className="w-full mt-4 bg-surface-container-high hover:bg-surface-bright py-2 rounded text-xs border border-outline-variant font-bold">
              REQUEST DIAGNOSTIC REPORT
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
