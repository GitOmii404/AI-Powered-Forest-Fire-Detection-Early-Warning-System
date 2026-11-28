import React, { useState, useRef } from 'react';
import { Upload, File, Loader2, AlertCircle, Check } from 'lucide-react';
import { uploadImage, uploadVideo } from '../services/api';

export default function FileUpload({ onUploadSuccess, defaultDetector = 'yolo' }) {
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);
  const [selectedDetector, setSelectedDetector] = useState(defaultDetector);
  const fileInputRef = useRef(null);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const processFile = async (file) => {
    if (!file) return;
    setUploading(true);
    setError(null);
    setSuccess(false);

    const isImage = file.type.startsWith('image/');
    const isVideo = file.type.startsWith('video/');

    if (!isImage && !isVideo) {
      setError("Unsupported file format. Please upload an image or video file.");
      setUploading(false);
      return;
    }

    try {
      let response;
      if (isImage) {
        response = await uploadImage(file, selectedDetector);
      } else {
        response = await uploadVideo(file, selectedDetector);
      }

      setSuccess(true);
      if (onUploadSuccess) {
        onUploadSuccess(response.data);
      }
    } catch (err) {
      console.error(err);
      setError(err.response?.data?.detail || "Media processing failed. Check network or server log.");
    } finally {
      setUploading(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      processFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      processFile(e.target.files[0]);
    }
  };

  return (
    <div className="glass-card p-5 flex flex-col gap-4">
      <div className="flex justify-between items-center pb-2 border-b border-outline-variant/20">
        <div>
          <h3 className="text-sm font-bold text-on-surface uppercase tracking-wider">AI Inference Testing</h3>
          <p className="text-[10px] text-on-surface-variant font-mono">Upload media for YOLOv11 evaluation</p>
        </div>
        <div className="flex gap-1.5 font-mono text-[10px]">
          <button
            onClick={() => setSelectedDetector('yolo')}
            className={`px-2.5 py-1 rounded font-bold transition-colors ${
              selectedDetector === 'yolo' ? 'bg-primary/20 text-primary border border-primary/50' : 'bg-surface-container-high/40 text-on-surface-variant'
            }`}
          >
            YOLOv11
          </button>
          <button
            onClick={() => setSelectedDetector('gmm')}
            className={`px-2.5 py-1 rounded font-bold transition-colors ${
              selectedDetector === 'gmm' ? 'bg-primary/20 text-primary border border-primary/50' : 'bg-surface-container-high/40 text-on-surface-variant'
            }`}
          >
            GMM (BG Subtraction)
          </button>
        </div>
      </div>

      <div
        onDragEnter={handleDrag}
        onDragOver={handleDrag}
        onDragLeave={handleDrag}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-xl p-8 flex flex-col items-center justify-center gap-3 cursor-pointer transition-all duration-300 ${
          dragActive
            ? 'border-primary bg-primary/5'
            : 'border-outline-variant/40 bg-surface-container-low/20 hover:border-primary/30 hover:bg-surface-container-low/40'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept="image/*,video/*"
          onChange={handleChange}
          disabled={uploading}
        />

        {uploading ? (
          <Loader2 className="w-10 h-10 text-primary animate-spin" />
        ) : success ? (
          <div className="w-10 h-10 rounded-full bg-emerald-500/10 flex items-center justify-center text-emerald-400">
            <Check className="w-5 h-5" />
          </div>
        ) : (
          <Upload className="w-10 h-10 text-on-surface-variant opacity-60 group-hover:opacity-100 transition-opacity" />
        )}

        <div className="text-center">
          <p className="text-xs font-bold text-on-surface">
            {uploading ? "Analyzing frame sequence..." : "Drag & Drop Target Imagery"}
          </p>
          <p className="text-[10px] text-on-surface-variant font-mono mt-1">
            Supports visible spectrum PNG, JPG, BMP, MP4 (Max 50MB)
          </p>
        </div>

        {!uploading && (
          <button className="mt-2 px-3 py-1.5 bg-primary text-black font-semibold text-xs rounded hover:bg-emerald-300 transition-colors">
            SELECT FILE
          </button>
        )}
      </div>

      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/20 text-red-400 text-xs font-mono rounded flex gap-2 items-start">
          <AlertCircle className="w-4.5 h-4.5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
