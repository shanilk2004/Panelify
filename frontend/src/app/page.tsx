'use client';

import React, { useState } from 'react';
import UploadZone from '@/components/UploadZone';
import PanelCanvas from '@/components/PanelCanvas';
import ExportBar from '@/components/ExportBar';
import ExportGallery from '@/components/ExportGallery';
import { NormalizedBox, UploadResponse, ExportedPanel } from '@/types';

export default function Home() {
  const [jobId, setJobId] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [boxes, setBoxes] = useState<NormalizedBox[]>([]);
  const [selectedBoxId, setSelectedBoxId] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [exportedPanels, setExportedPanels] = useState<ExportedPanel[] | null>(null);

  const handleUploadSuccess = (data: UploadResponse) => {
    setJobId(data.job_id);
    setPreviewUrl(data.preview_url);
    setBoxes(data.boxes);
    setSelectedBoxId(data.boxes.length > 0 ? data.boxes[0].id : null);
    setExportedPanels(null);
  };

  const handleReset = () => {
    setJobId(null);
    setPreviewUrl(null);
    setBoxes([]);
    setSelectedBoxId(null);
    setExportedPanels(null);
  };

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col">
      {/* Top Header */}
      <header className="border-b border-zinc-800 bg-zinc-900/60 backdrop-blur sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <span className="text-xl font-black bg-gradient-to-r from-indigo-400 via-purple-400 to-pink-400 bg-clip-text text-transparent">
              PANELIFY
            </span>
            <span className="text-xs px-2 py-0.5 rounded-full bg-zinc-800 text-zinc-400 font-mono">
              HITL 12K Upscaler
            </span>
          </div>

          {(previewUrl || exportedPanels) && (
            <button
              onClick={handleReset}
              className="text-xs px-3 py-1.5 rounded-lg border border-zinc-700 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 transition"
            >
              Upload New Page
            </button>
          )}
        </div>
      </header>

      {/* Main Workspace Body */}
      <div className="flex-1 flex flex-col items-center justify-start p-4">
        {!previewUrl ? (
          <div className="w-full flex-1 flex flex-col items-center justify-center my-auto">
            <div className="text-center mb-6">
              <h1 className="text-3xl font-extrabold text-white tracking-tight sm:text-4xl">
                Human-in-the-Loop Manga Panel Cropper
              </h1>
              <p className="mt-2 text-sm text-zinc-400 max-w-lg mx-auto">
                Auto-detect panels with OpenCV, adjust bounding boxes for character pop-outs, and batch upscale up to 12K resolution on Intel Iris Xe.
              </p>
            </div>
            <UploadZone
              onUploadSuccess={handleUploadSuccess}
              isLoading={isUploading}
              setIsLoading={setIsUploading}
            />
          </div>
        ) : exportedPanels ? (
          /* View Exported Results */
          <ExportGallery
            panels={exportedPanels}
            onBackToEdit={() => setExportedPanels(null)}
          />
        ) : (
          /* Interactive Editor Mode */
          <div className="w-full flex flex-col items-center">
            <PanelCanvas
              previewUrl={previewUrl}
              boxes={boxes}
              onBoxesChange={setBoxes}
              selectedBoxId={selectedBoxId}
              onSelectBox={setSelectedBoxId}
            />

            {jobId && (
              <ExportBar
                jobId={jobId}
                boxes={boxes}
                onJobCompleted={(panels) => setExportedPanels(panels)}
                isProcessing={isProcessing}
                setIsProcessing={setIsProcessing}
              />
            )}
          </div>
        )}
      </div>
    </main>
  );
}
