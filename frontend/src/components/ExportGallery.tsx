'use client';

import React from 'react';
import { ExportedPanel } from '@/types';

interface ExportGalleryProps {
  panels: ExportedPanel[];
  onBackToEdit: () => void;
}

export default function ExportGallery({ panels, onBackToEdit }: ExportGalleryProps) {
  const backendUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

  const formatFileSize = (bytes: number): string => {
    if (!bytes) return '';
    const mb = bytes / (1024 * 1024);
    if (mb >= 1) return `${mb.toFixed(2)} MB`;
    return `${(bytes / 1024).toFixed(1)} KB`;
  };

  const handleDownloadAll = () => {
    panels.forEach((p, index) => {
      setTimeout(() => {
        const link = document.createElement('a');
        link.href = `${backendUrl}/workspace/exports/${p.file_path ? p.file_path.split(/[/\\]/).slice(-2).join('/') : p.filename}`;
        // Fallback to direct url
        link.href = `${backendUrl}${p.url || `/workspace/exports/${p.filename}`}`;
        link.download = p.filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      }, index * 250);
    });
  };

  return (
    <div className="w-full max-w-6xl mx-auto my-6 px-4">
      {/* Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-5 bg-zinc-900 border border-zinc-800 rounded-2xl shadow-xl mb-6">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center space-x-2">
            <span>Exported Panels</span>
            <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              {panels.length} Ready
            </span>
          </h2>
          <p className="text-xs text-zinc-400 mt-1">
            Lossless crops at high resolution ready for viewing, archiving, or mobile reading.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <button
            onClick={onBackToEdit}
            className="px-4 py-2 rounded-xl text-xs font-semibold bg-zinc-800 hover:bg-zinc-700 text-zinc-200 transition"
          >
            ← Adjust Boxes
          </button>
          <button
            onClick={handleDownloadAll}
            className="px-5 py-2 rounded-xl text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white shadow-lg shadow-emerald-600/25 transition"
          >
            Download All ({panels.length})
          </button>
        </div>
      </div>

      {/* Grid of Exported Panels */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {panels.map((panel, idx) => {
          const fileUrl = `${backendUrl}${panel.url}`;

          return (
            <div
              key={panel.id || idx}
              className="group flex flex-col bg-zinc-900 border border-zinc-800 hover:border-zinc-700 rounded-2xl overflow-hidden shadow-lg transition-all duration-200"
            >
              {/* Image Preview Box */}
              <div className="relative aspect-[4/3] bg-zinc-950 flex items-center justify-center p-3 overflow-hidden">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={fileUrl}
                  alt={panel.filename}
                  className="max-h-full max-w-full object-contain rounded-lg shadow-md group-hover:scale-[1.02] transition-transform duration-200"
                />
                <div className="absolute top-3 left-3 px-2 py-0.5 rounded-md bg-zinc-900/80 backdrop-blur border border-zinc-700 text-[11px] font-bold text-zinc-200">
                  Panel #{panel.panel_index || idx + 1}
                </div>
              </div>

              {/* Panel Details & Individual Download */}
              <div className="p-4 flex items-center justify-between border-t border-zinc-800/80 bg-zinc-900/60">
                <div>
                  <p className="text-sm font-semibold text-zinc-200">{panel.filename}</p>
                  <p className="text-xs text-zinc-500 font-mono mt-0.5">
                    {panel.width && panel.height ? `${panel.width} × ${panel.height} px` : ''}
                    {panel.file_size ? ` • ${formatFileSize(panel.file_size)}` : ''}
                  </p>
                </div>

                <a
                  href={fileUrl}
                  download={panel.filename}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium bg-zinc-800 hover:bg-indigo-600 hover:text-white text-zinc-300 transition-colors"
                >
                  Download
                </a>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
