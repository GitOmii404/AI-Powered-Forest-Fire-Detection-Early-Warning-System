import React, { useState, useEffect } from 'react';
import CameraWindow from '../components/CameraWindow';
import FileUpload from '../components/FileUpload';
import DetectionCard from '../components/DetectionCard';
import { getDetections } from '../services/api';
import { Image as ImageIcon, Eye, ShieldAlert, Cpu } from 'lucide-react';

export default function ImageDetectionPage() {
  const [detections, setDetections] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchDetections = async () => {
    try {
      const res = await getDetections();
      setDetections(res.data);
    } catch (e) {
      console.error('Failed to load detection logs:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDetections();
  }, []);

  const handleUploadSuccess = (newDetection) => {
    // Append the newly created detection on top of the list
    setDetections(prev => [newDetection, ...prev]);
  };

  const fireCount = detections.filter(d => d.has_fire).length;
  const smokeCount = detections.filter(d => d.has_smoke).length;

  return (
    <div className="space-y-6">
      {/* Page Title */}
      <div>
        <h2 className="text-xl font-bold text-on-surface">IGNIS-VISION AI Console</h2>
        <p className="text-xs text-on-surface-variant font-mono">Execute real-time computer vision threat classification via YOLOv11</p>
      </div>

      {/* Metrics Header */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 font-mono text-xs">
        <div className="glass-card p-4">
          <span className="text-[10px] text-on-surface-variant uppercase">Model Pipeline</span>
          <h4 className="text-sm font-bold text-on-surface mt-1">YOLOv11 Production</h4>
        </div>
        <div className="glass-card p-4">
          <span className="text-[10px] text-on-surface-variant uppercase">Total Frames Analyzed</span>
          <h4 className="text-sm font-bold text-on-surface mt-1">{detections.length}</h4>
        </div>
        <div className="glass-card p-4">
          <span className="text-[10px] text-on-surface-variant uppercase">Active Fire Detections</span>
          <h4 className="text-sm font-bold text-red-400 mt-1">{fireCount}</h4>
        </div>
        <div className="glass-card p-4">
          <span className="text-[10px] text-on-surface-variant uppercase">Active Smoke Detections</span>
          <h4 className="text-sm font-bold text-amber-400 mt-1">{smokeCount}</h4>
        </div>
      </div>

      {/* Main interactive split panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left column: Feed and Upload control */}
        <div className="lg:col-span-7 space-y-6">
          <CameraWindow />
          <FileUpload onUploadSuccess={handleUploadSuccess} />
        </div>

        {/* Right column: Recent detections log gallery */}
        <div className="lg:col-span-5 flex flex-col h-full min-h-[500px]">
          <div className="glass-card p-5 flex flex-col h-full">
            <div className="mb-4 pb-2 border-b border-outline-variant/20 flex justify-between items-center">
              <div>
                <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">AI Inference Logs</h3>
                <p className="text-[10px] text-on-surface-variant font-mono">Recent classification verdicts and bounding box indices</p>
              </div>
              <button
                onClick={fetchDetections}
                className="text-[10px] font-mono text-primary font-bold hover:underline"
              >
                RE-SYNC
              </button>
            </div>

            <div className="flex-1 overflow-y-auto pr-1 space-y-4 max-h-[750px] scrollbar-thin">
              {loading ? (
                <div className="h-48 flex items-center justify-center text-xs font-mono text-on-surface-variant skeleton rounded-lg">
                  Retrieving model gallery logs...
                </div>
              ) : detections.length === 0 ? (
                <div className="h-48 flex flex-col items-center justify-center text-on-surface-variant gap-2 bg-surface-container-low/20 rounded-lg border border-dashed border-outline-variant/20">
                  <ImageIcon className="w-8 h-8 opacity-40" />
                  <span className="text-xs font-mono">No inference logs recorded</span>
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {detections.map(det => (
                    <DetectionCard key={det.id} detection={det} />
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
