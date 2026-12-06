'use client';

import React, { useState, useEffect } from 'react';
import { NormalizedBox, JobStatus, ExportedPanel, QualityPreset } from '@/types';

interface ExportBarProps {
  jobId: string;
  boxes: NormalizedBox[];
  onJobCompleted: (panels: ExportedPanel[]) => void;
  isProcessing: boolean;
  setIsProcessing: (val: boolean) => void;
}

export default function ExportBar({
  jobId,
  boxes,
  onJobCompleted,
  isProcessing,
  setIsProcessing,
}: ExportBarProps) {
  const [qualityPreset, setQualityPreset] = useState<QualityPreset>('1440p');
  const [noiseLevel, setNoiseLevel] = useState<0 | 1 | 2 | 3>(1);
  const [progress, setProgress] = useState<number>(0);
  const [progressMessage, setProgressMessage] = useState<string>('');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const backendUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

  const handleStartProcess = async () => {
    if (boxes.length === 0) {
      setErrorMessage('Please create or adjust at least 1 bounding box before upscaling.');
      return;
    }

    setErrorMessage(null);
    setIsProcessing(true);
    setProgress(5);
    setProgressMessage('Queueing crop-first upscaling tasks...');

    try {
      const res = await fetch(`${backendUrl}/api/process`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          boxes,
          quality_preset: qualityPreset,
          noise_level: noiseLevel,
        }),
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.detail || `Request failed with status ${res.status}`);
      }
    } catch (err: any) {
      setIsProcessing(false);
      setErrorMessage(err.message || 'Failed to start upscaling job.');
    }
  };

  // Poll status endpoint while processing
  useEffect(() => {
    if (!isProcessing) return;

    let intervalId: NodeJS.Timeout;

    const checkStatus = async () => {
      try {
        const res = await fetch(`${backendUrl}/api/status/${jobId}`);
        if (!res.ok) return;

        const data: JobStatus = await res.json();
        setProgress(data.progress);
        if (data.message) setProgressMessage(data.message);

        if (data.status === 'completed') {
          setIsProcessing(false);
          onJobCompleted(data.output_files);
        } else if (data.status === 'failed') {
          setIsProcessing(false);
          setErrorMessage(data.error || 'Upscaling failed.');
        }
      } catch (err) {
        // network retry
      }
    };

    intervalId = setInterval(checkStatus, 1000);
    checkStatus();

    return () => clearInterval(intervalId);
  }, [isProcessing, jobId, backendUrl, onJobCompleted, setIsProcessing]);

  return (
    <div className="w-full max-w-5xl mx-auto my-4 p-5 bg-zinc-900 border border-zinc-800 rounded-2xl shadow-xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* Settings Group */}
        <div className="flex flex-wrap items-center gap-5 text-sm">
          {/* Target Quality Preset */}
          <div className="flex items-center space-x-2">
            <span className="text-zinc-400 font-medium">Target Quality:</span>
            <select
              disabled={isProcessing}
              value={qualityPreset}
              onChange={(e) => setQualityPreset(e.target.value as QualityPreset)}
              className="bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-xs text-zinc-200 font-medium focus:outline-none focus:border-indigo-500"
            >
              <option value="1080p">1080p Native (1080px+)</option>
              <option value="1440p">1440p Crisp (1440px+ — Recommended)</option>
              <option value="4k">4K Archival (2160px+)</option>
            </select>
          </div>

          {/* Denoise Level */}
          <div className="flex items-center space-x-2">
            <span className="text-zinc-400 font-medium">Denoise:</span>
            <select
              disabled={isProcessing}
              value={noiseLevel}
              onChange={(e) => setNoiseLevel(Number(e.target.value) as any)}
              className="bg-zinc-950 border border-zinc-800 rounded-lg px-2.5 py-1.5 text-xs text-zinc-200 focus:outline-none focus:border-indigo-500"
            >
              <option value={0}>Level 0 (None)</option>
              <option value={1}>Level 1 (Light / Recommended)</option>
              <option value={2}>Level 2 (Medium)</option>
              <option value={3}>Level 3 (Heavy)</option>
            </select>
          </div>
        </div>

        {/* Action Button */}
        <div>
          <button
            onClick={handleStartProcess}
            disabled={isProcessing || boxes.length === 0}
            className="flex items-center space-x-2 px-6 py-2.5 rounded-xl font-semibold text-sm bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-600 hover:to-purple-700 text-white shadow-lg shadow-indigo-500/25 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200"
          >
            {isProcessing ? (
              <>
                <svg className="animate-spin h-4 w-4 text-white" viewBox="0 0 24 24">
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                    fill="none"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8v8H4z"
                  />
                </svg>
                <span>Processing... {progress}%</span>
              </>
            ) : (
              <span>Upscale & Crop ({boxes.length} {boxes.length === 1 ? 'Panel' : 'Panels'})</span>
            )}
          </button>
        </div>
      </div>

      {/* Live Progress Bar */}
      {isProcessing && (
        <div className="mt-4 pt-3 border-t border-zinc-800/80">
          <div className="flex justify-between items-center text-xs text-zinc-400 mb-1.5 font-mono">
            <span>{progressMessage || 'Processing panels individually...'}</span>
            <span>{progress}%</span>
          </div>
          <div className="w-full bg-zinc-950 h-2.5 rounded-full overflow-hidden border border-zinc-800">
            <div
              className="bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {errorMessage && (
        <div className="mt-3 p-3 bg-red-900/40 border border-red-700/60 rounded-xl text-red-200 text-xs text-center">
          {errorMessage}
        </div>
      )}
    </div>
  );
}
