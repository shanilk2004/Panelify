'use client';

import React, { useState, useRef } from 'react';
import { UploadResponse } from '@/types';

interface UploadZoneProps {
  onUploadSuccess: (data: UploadResponse) => void;
  isLoading: boolean;
  setIsLoading: (loading: boolean) => void;
}

export default function UploadZone({ onUploadSuccess, isLoading, setIsLoading }: UploadZoneProps) {
  const [isDragOver, setIsDragOver] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFile = async (file: File) => {
    if (!file.type.match(/^image\/(png|jpeg|jpg|webp)$/i)) {
      setErrorMessage('Please upload a valid comic/manga page (PNG, JPG, or WEBP).');
      return;
    }

    setErrorMessage(null);
    setIsLoading(true);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const backendUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const res = await fetch(`${backendUrl}/api/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        throw new Error(errorData.detail || `Upload failed with status ${res.status}`);
      }

      const data: UploadResponse = await res.json();
      onUploadSuccess(data);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to upload image. Is the backend running on port 8000?');
    } finally {
      setIsLoading(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto my-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`relative border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all duration-200 ${
          isDragOver
            ? 'border-indigo-500 bg-indigo-500/10 scale-[1.01]'
            : 'border-zinc-700 bg-zinc-900/60 hover:border-zinc-500 hover:bg-zinc-800/40'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) {
              handleFile(e.target.files[0]);
            }
          }}
        />

        <div className="flex flex-col items-center justify-center space-y-4">
          <div className="w-16 h-16 rounded-full bg-zinc-800 flex items-center justify-center text-zinc-300 shadow-inner">
            <svg
              className="w-8 h-8"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={1.8}
                d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"
              />
            </svg>
          </div>

          <div>
            <p className="text-lg font-medium text-zinc-200">
              {isLoading ? 'Detecting panels & preparing preview...' : 'Drop comic/manga page here or click to browse'}
            </p>
            <p className="text-sm text-zinc-500 mt-1">
              Supports PNG, JPG, or WEBP • Auto panel detection with OpenCV
            </p>
          </div>

          {isLoading && (
            <div className="flex items-center space-x-2 text-indigo-400 text-sm">
              <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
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
              <span>Analyzing gutters and borders...</span>
            </div>
          )}
        </div>
      </div>

      {errorMessage && (
        <div className="mt-3 p-3 bg-red-900/40 border border-red-700/60 rounded-lg text-red-200 text-sm text-center">
          {errorMessage}
        </div>
      )}
    </div>
  );
}
