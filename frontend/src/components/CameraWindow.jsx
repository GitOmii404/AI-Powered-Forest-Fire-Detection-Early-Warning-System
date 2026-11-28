import React, { useState, useEffect } from 'react';
import { Play, Square, Camera, Loader2, AlertCircle } from 'lucide-react';
import { startCamera, stopCamera } from '../services/api';
import { useWebSocket } from '../context/WebSocketContext';

export default function CameraWindow() {
  const { latestMessage } = useWebSocket();
  const [isActive, setIsActive] = useState(false);
  const [loading, setLoading] = useState(false);
  const [detector, setDetector] = useState('yolo');
  const [streamData, setStreamData] = useState({
    image_url: null,
    detections: [],
    fps: 0,
  });
  const [error, setError] = useState(null);

  // Synchronize stream data from websocket broadcasts
  useEffect(() => {
    if (latestMessage && latestMessage.type === 'camera_stream') {
      setStreamData({
        image_url: latestMessage.image_url,
        detections: latestMessage.detections || [],
        fps: latestMessage.fps || 0,
      });
      // Ensure we reflect active status if receiving stream messages
      setIsActive(true);
    }
  }, [latestMessage]);

  const handleStart = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await startCamera(detector);
      if (res.data.status === 'started' || res.data.status === 'already_active') {
        setIsActive(true);
      }
    } catch (err) {
      console.error(err);
      setError("Failed to start camera. Check hardware permission or server configuration.");
    } finally {
      setLoading(false);
    }
  };

  const handleStop = async () => {
    setLoading(true);
    try {
      await stopCamera();
      setIsActive(false);
      setStreamData({ image_url: null, detections: [], fps: 0 });
    } catch (err) {
      console.error(err);
      setError("Failed to cleanly shut down camera stream.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass-card p-5 flex flex-col h-full min-h-[420px]">
      {/* Title block */}
      <div className="flex justify-between items-center pb-3 border-b border-outline-variant/20 mb-4">
        <div>
          <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">Live Video Stream</h3>
          <p className="text-[10px] text-on-surface-variant font-mono">Webcam or synthetic CV frame feedback</p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={detector}
            onChange={(e) => setDetector(e.target.value)}
            disabled={isActive}
            className="bg-surface-container-high/60 border border-outline-variant/30 text-on-surface font-mono text-[10px] px-2 py-1 rounded"
          >
            <option value="yolo">YOLOv11 Production</option>
            <option value="gmm">GMM Academic</option>
          </select>
        </div>
      </div>

      {/* Screen area */}
      <div className="flex-1 bg-surface-container-lowest/70 border border-outline-variant/20 rounded-xl relative overflow-hidden flex flex-col justify-center items-center min-h-[250px]">
        {isActive && streamData.image_url ? (
          <div className="relative w-full h-full">
            <img
              src={streamData.image_url}
              alt="Live AI Stream"
              className="w-full h-full object-contain"
            />
            {/* Live indicator overlay */}
            <div className="absolute top-3 left-3 bg-red-600/90 text-white font-mono text-[9px] font-bold px-2 py-0.5 rounded flex items-center gap-1.5 shadow">
              <span className="w-1.5 h-1.5 rounded-full bg-white animate-ping" />
              LIVE FEED
            </div>
            {/* FPS overlay */}
            {streamData.fps > 0 && (
              <div className="absolute bottom-3 right-3 bg-black/60 backdrop-blur text-primary font-mono text-[10px] font-bold px-2 py-0.5 rounded">
                FPS: {streamData.fps.toFixed(1)}
              </div>
            )}
          </div>
        ) : (
          <div className="text-center p-6 flex flex-col items-center gap-2 text-on-surface-variant">
            <Camera className="w-10 h-10 opacity-30" />
            <span className="text-xs font-mono">Live Video Stream Inactive</span>
            <span className="text-[10px] font-mono opacity-60">Click start to launch camera loop</span>
          </div>
        )}

        {loading && (
          <div className="absolute inset-0 bg-black/55 backdrop-blur-sm flex items-center justify-center">
            <Loader2 className="w-8 h-8 text-primary animate-spin" />
          </div>
        )}
      </div>

      {/* Action tray */}
      <div className="flex justify-between items-center mt-4 pt-3 border-t border-outline-variant/15">
        <div className="flex gap-2">
          {!isActive ? (
            <button
              onClick={handleStart}
              disabled={loading}
              className="flex items-center gap-1.5 bg-primary text-black font-mono text-[10px] font-bold px-4 py-2 rounded shadow hover:bg-emerald-300 transition-colors"
            >
              <Play className="w-3.5 h-3.5 fill-black" />
              START FEED
            </button>
          ) : (
            <button
              onClick={handleStop}
              disabled={loading}
              className="flex items-center gap-1.5 bg-red-600 text-white font-mono text-[10px] font-bold px-4 py-2 rounded shadow hover:bg-red-500 transition-colors"
            >
              <Square className="w-3.5 h-3.5 fill-white" />
              STOP FEED
            </button>
          )}
        </div>

        {/* Detections summary */}
        {isActive && streamData.detections.length > 0 && (
          <div className="flex gap-2">
            {streamData.detections.map((det, idx) => (
              <span
                key={idx}
                className={`font-mono text-[9px] px-1.5 py-0.5 rounded font-bold ${
                  det.class.includes('fire') ? 'bg-red-500/20 text-red-400' : 'bg-amber-500/20 text-amber-400'
                }`}
              >
                {det.class.toUpperCase()} ({Math.round(det.confidence * 100)}%)
              </span>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="p-2.5 bg-red-500/10 border border-red-500/20 text-red-400 text-[10px] font-mono rounded mt-3 flex gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
