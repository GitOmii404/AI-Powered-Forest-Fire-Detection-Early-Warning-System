import React, { useState } from 'react';
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, Legend, CartesianGrid } from 'recharts';

export default function LiveChart({ data, title }) {
  const [activeMetric, setActiveMetric] = useState('temperature');

  const metrics = [
    { key: 'temperature', name: 'Temperature (°C)', color: '#ef4444', gradientId: 'tempGrad' },
    { key: 'humidity', name: 'Humidity (%)', color: '#3b82f6', gradientId: 'humGrad' },
    { key: 'smoke_ppm', name: 'Smoke (PPM)', color: '#eab308', gradientId: 'smokeGrad' },
    { key: 'wind_speed', name: 'Wind (km/h)', color: '#10b981', gradientId: 'windGrad' }
  ];

  const selectedMetric = metrics.find(m => m.key === activeMetric);

  // Format historical timestamps for X axis
  const chartData = data.map(d => {
    let label = '';
    if (d._receivedAt) {
      const date = new Date(d._receivedAt);
      label = date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }
    return {
      ...d,
      timeLabel: label
    };
  });

  return (
    <div className="glass-card p-5 flex flex-col h-[400px]">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-6">
        <div>
          <h3 className="text-base font-bold text-on-surface">{title || 'Live Sensor Analytics'}</h3>
          <p className="text-xs text-on-surface-variant">Real-time telemetry timeseries streaming via WebSockets</p>
        </div>
        <div className="flex gap-2 self-stretch sm:self-auto overflow-x-auto scrollbar-hide">
          {metrics.map(m => (
            <button
              key={m.key}
              onClick={() => setActiveMetric(m.key)}
              className={`px-3 py-1.5 rounded-lg border text-xs font-semibold whitespace-nowrap transition-all duration-200 ${
                activeMetric === m.key
                  ? 'bg-primary/20 text-primary border-primary/50'
                  : 'bg-surface-container-high/40 border-outline-variant/30 text-on-surface-variant hover:text-on-surface'
              }`}
            >
              {m.name.split(' ')[0]}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 w-full text-xs font-mono">
        {chartData.length === 0 ? (
          <div className="h-full flex items-center justify-center text-on-surface-variant bg-surface-container-low/20 rounded-lg border border-dashed border-outline-variant/20">
            Waiting for live telemetry transmission...
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <defs>
                {metrics.map(m => (
                  <linearGradient key={m.gradientId} id={m.gradientId} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={m.color} stopOpacity={0.3} />
                    <stop offset="95%" stopColor={m.color} stopOpacity={0.0} />
                  </linearGradient>
                ))}
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#272b29" opacity={0.3} />
              <XAxis
                dataKey="timeLabel"
                stroke="#89938d"
                tickLine={false}
                axisLine={false}
                dy={10}
              />
              <YAxis
                stroke="#89938d"
                tickLine={false}
                axisLine={false}
                dx={-5}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#1d201e',
                  borderColor: '#404944',
                  borderRadius: '8px',
                  color: '#e1e3e0'
                }}
              />
              <Area
                type="monotone"
                dataKey={activeMetric}
                name={selectedMetric.name}
                stroke={selectedMetric.color}
                strokeWidth={2}
                fillOpacity={1}
                fill={`url(#${selectedMetric.gradientId})`}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
