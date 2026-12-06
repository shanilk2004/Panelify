'use client';

import React, { useState, useRef, useEffect, useCallback } from 'react';
import { NormalizedBox, HandleType } from '@/types';

interface PanelCanvasProps {
  previewUrl: string;
  boxes: NormalizedBox[];
  onBoxesChange: (boxes: NormalizedBox[]) => void;
  selectedBoxId: string | null;
  onSelectBox: (id: string | null) => void;
}

interface DragState {
  type: 'move' | 'resize' | 'create';
  boxId?: string;
  handle?: HandleType;
  startX: number;        // in normalized (0.0 to 1.0)
  startY: number;
  origBox?: NormalizedBox;
  currentX: number;
  currentY: number;
}

export default function PanelCanvas({
  previewUrl,
  boxes,
  onBoxesChange,
  selectedBoxId,
  onSelectBox,
}: PanelCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);

  const [dragState, setDragState] = useState<DragState | null>(null);
  const [history, setHistory] = useState<NormalizedBox[][]>([]);
  const [historyIndex, setHistoryIndex] = useState<number>(-1);

  // Initialize history
  useEffect(() => {
    if (history.length === 0 && boxes.length > 0) {
      setHistory([boxes]);
      setHistoryIndex(0);
    }
  }, [boxes, history.length]);

  const pushHistory = useCallback((newBoxes: NormalizedBox[]) => {
    setHistory((prev) => {
      const sliced = prev.slice(0, historyIndex + 1);
      return [...sliced, newBoxes];
    });
    setHistoryIndex((prev) => prev + 1);
    onBoxesChange(newBoxes);
  }, [historyIndex, onBoxesChange]);

  const undo = useCallback(() => {
    if (historyIndex > 0) {
      const prevBoxes = history[historyIndex - 1];
      setHistoryIndex(historyIndex - 1);
      onBoxesChange(prevBoxes);
    }
  }, [history, historyIndex, onBoxesChange]);

  // Convert pointer clientX/clientY to normalized coordinates (0.0 to 1.0)
  // using imgRef.current.getBoundingClientRect()
  const getNormalizedPoint = useCallback((clientX: number, clientY: number): { x: number; y: number } | null => {
    if (!imgRef.current) return null;
    const rect = imgRef.current.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;

    const normX = (clientX - rect.left) / rect.width;
    const normY = (clientY - rect.top) / rect.height;

    return {
      x: Math.max(0.0, Math.min(1.0, normX)),
      y: Math.max(0.0, Math.min(1.0, normY)),
    };
  }, []);

  // Handle keyboard shortcuts (Delete box, Ctrl+Z undo)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.key === 'Delete' || e.key === 'Backspace') && selectedBoxId) {
        e.preventDefault();
        const nextBoxes = boxes.filter((b) => b.id !== selectedBoxId);
        onSelectBox(null);
        pushHistory(nextBoxes);
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        undo();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [boxes, selectedBoxId, pushHistory, onSelectBox, undo]);

  // Handle Drag Move & Resize
  useEffect(() => {
    if (!dragState) return;

    const handlePointerMove = (e: PointerEvent) => {
      const pt = getNormalizedPoint(e.clientX, e.clientY);
      if (!pt) return;

      if (dragState.type === 'move' && dragState.origBox && dragState.boxId) {
        const dx = pt.x - dragState.startX;
        const dy = pt.y - dragState.startY;

        const orig = dragState.origBox;
        let newX = orig.x + dx;
        let newY = orig.y + dy;

        // Clamp inside bounds
        newX = Math.max(0, Math.min(1.0 - orig.width, newX));
        newY = Math.max(0, Math.min(1.0 - orig.height, newY));

        const updated = boxes.map((b) =>
          b.id === dragState.boxId ? { ...b, x: round4(newX), y: round4(newY) } : b
        );
        onBoxesChange(updated);
      } else if (dragState.type === 'resize' && dragState.origBox && dragState.boxId && dragState.handle) {
        const orig = dragState.origBox;
        const h = dragState.handle;

        let left = orig.x;
        let top = orig.y;
        let right = orig.x + orig.width;
        let bottom = orig.y + orig.height;

        if (h.includes('w')) {
          left = Math.min(Math.max(0, pt.x), right - 0.01);
        }
        if (h.includes('e')) {
          right = Math.max(Math.min(1.0, pt.x), left + 0.01);
        }
        if (h.includes('n')) {
          top = Math.min(Math.max(0, pt.y), bottom - 0.01);
        }
        if (h.includes('s')) {
          bottom = Math.max(Math.min(1.0, pt.y), top + 0.01);
        }

        const newBox: NormalizedBox = {
          id: dragState.boxId,
          x: round4(left),
          y: round4(top),
          width: round4(right - left),
          height: round4(bottom - top),
        };

        const updated = boxes.map((b) => (b.id === dragState.boxId ? newBox : b));
        onBoxesChange(updated);
      } else if (dragState.type === 'create') {
        setDragState((prev) => (prev ? { ...prev, currentX: pt.x, currentY: pt.y } : null));
      }
    };

    const handlePointerUp = () => {
      if (dragState.type === 'create') {
        const x1 = Math.min(dragState.startX, dragState.currentX);
        const y1 = Math.min(dragState.startY, dragState.currentY);
        const x2 = Math.max(dragState.startX, dragState.currentX);
        const y2 = Math.max(dragState.startY, dragState.currentY);

        const w = x2 - x1;
        const h = y2 - y1;

        // Minimum box size threshold (1% width/height) to prevent stray clicks
        if (w >= 0.015 && h >= 0.015) {
          const newId = `box-${Date.now()}`;
          const newBox: NormalizedBox = {
            id: newId,
            x: round4(x1),
            y: round4(y1),
            width: round4(w),
            height: round4(h),
          };
          const nextBoxes = [...boxes, newBox];
          pushHistory(nextBoxes);
          onSelectBox(newId);
        }
      } else if (dragState.type === 'move' || dragState.type === 'resize') {
        pushHistory(boxes);
      }

      setDragState(null);
    };

    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', handlePointerUp);

    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', handlePointerUp);
    };
  }, [dragState, boxes, getNormalizedPoint, onBoxesChange, pushHistory, onSelectBox]);

  const startResize = (e: React.PointerEvent, box: NormalizedBox, handle: HandleType) => {
    e.stopPropagation();
    const pt = getNormalizedPoint(e.clientX, e.clientY);
    if (!pt) return;
    onSelectBox(box.id);
    setDragState({
      type: 'resize',
      boxId: box.id,
      handle,
      startX: pt.x,
      startY: pt.y,
      origBox: { ...box },
      currentX: pt.x,
      currentY: pt.y,
    });
  };

  const startMove = (e: React.PointerEvent, box: NormalizedBox) => {
    e.stopPropagation();
    const pt = getNormalizedPoint(e.clientX, e.clientY);
    if (!pt) return;
    onSelectBox(box.id);
    setDragState({
      type: 'move',
      boxId: box.id,
      startX: pt.x,
      startY: pt.y,
      origBox: { ...box },
      currentX: pt.x,
      currentY: pt.y,
    });
  };

  const startCreate = (e: React.PointerEvent) => {
    // Only trigger if clicking on canvas backdrop
    if (e.target !== containerRef.current && e.target !== imgRef.current) return;
    const pt = getNormalizedPoint(e.clientX, e.clientY);
    if (!pt) return;
    onSelectBox(null);
    setDragState({
      type: 'create',
      startX: pt.x,
      startY: pt.y,
      currentX: pt.x,
      currentY: pt.y,
    });
  };

  const deleteSelected = () => {
    if (!selectedBoxId) return;
    const nextBoxes = boxes.filter((b) => b.id !== selectedBoxId);
    onSelectBox(null);
    pushHistory(nextBoxes);
  };

  const addFullPageBox = () => {
    const newId = `box-${Date.now()}`;
    const newBox: NormalizedBox = {
      id: newId,
      x: 0.05,
      y: 0.05,
      width: 0.9,
      height: 0.9,
    };
    const nextBoxes = [...boxes, newBox];
    pushHistory(nextBoxes);
    onSelectBox(newId);
  };

  const backendUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
  const fullPreviewUrl = previewUrl.startsWith('http') ? previewUrl : `${backendUrl}${previewUrl}`;

  return (
    <div className="flex flex-col items-center w-full max-w-5xl mx-auto my-4">
      {/* Canvas Controls Toolbar */}
      <div className="flex flex-wrap items-center justify-between w-full px-4 py-2 mb-3 bg-zinc-900 border border-zinc-800 rounded-xl text-xs text-zinc-300">
        <div className="flex items-center space-x-3">
          <span className="font-semibold text-zinc-200">
            {boxes.length} {boxes.length === 1 ? 'Panel' : 'Panels'} Detected
          </span>
          <span className="text-zinc-600">|</span>
          <span className="text-zinc-400">
            Click & drag to draw new • Drag edges/corners for pop-outs
          </span>
        </div>

        <div className="flex items-center space-x-2 mt-2 sm:mt-0">
          <button
            onClick={undo}
            disabled={historyIndex <= 0}
            className="px-2.5 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 disabled:opacity-40 disabled:cursor-not-allowed transition"
            title="Ctrl+Z"
          >
            Undo
          </button>
          <button
            onClick={addFullPageBox}
            className="px-2.5 py-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 transition"
          >
            + Add Box
          </button>
          <button
            onClick={deleteSelected}
            disabled={!selectedBoxId}
            className="px-2.5 py-1.5 rounded-lg bg-red-900/60 hover:bg-red-800 text-red-200 disabled:opacity-40 disabled:cursor-not-allowed transition"
            title="Delete / Backspace"
          >
            Delete Selected
          </button>
        </div>
      </div>

      {/* Editor Canvas Container */}
      <div
        ref={containerRef}
        onPointerDown={startCreate}
        className="relative inline-block select-none overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950 shadow-2xl cursor-crosshair max-w-full"
      >
        {/* Manga Page Preview Image */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          ref={imgRef}
          src={fullPreviewUrl}
          alt="Manga page preview"
          draggable={false}
          className="block max-h-[78vh] w-auto object-contain pointer-events-auto"
        />

        {/* Normalized Bounding Boxes Overlay */}
        {boxes.map((box, idx) => {
          const isSelected = box.id === selectedBoxId;
          const leftPct = `${box.x * 100}%`;
          const topPct = `${box.y * 100}%`;
          const widthPct = `${box.width * 100}%`;
          const heightPct = `${box.height * 100}%`;

          return (
            <div
              key={box.id}
              onPointerDown={(e) => startMove(e, box)}
              style={{
                left: leftPct,
                top: topPct,
                width: widthPct,
                height: heightPct,
              }}
              className={`absolute border-2 transition-colors cursor-move group ${
                isSelected
                  ? 'border-indigo-400 bg-indigo-500/15 shadow-[0_0_15px_rgba(99,102,241,0.4)] z-20'
                  : 'border-emerald-400/80 bg-emerald-500/10 hover:border-emerald-300 z-10'
              }`}
            >
              {/* Panel Index Badge */}
              <div
                className={`absolute top-1 left-1 px-1.5 py-0.5 rounded text-[11px] font-bold shadow-sm pointer-events-none ${
                  isSelected ? 'bg-indigo-600 text-white' : 'bg-emerald-600 text-white'
                }`}
              >
                #{idx + 1}
              </div>

              {/* 8 Resize Handles (Rendered when selected) */}
              {isSelected && (
                <>
                  <Handle cursor="nw-resize" position="-top-1.5 -left-1.5" onPointerDown={(e) => startResize(e, box, 'nw')} />
                  <Handle cursor="n-resize" position="-top-1.5 left-1/2 -translate-x-1/2" onPointerDown={(e) => startResize(e, box, 'n')} />
                  <Handle cursor="ne-resize" position="-top-1.5 -right-1.5" onPointerDown={(e) => startResize(e, box, 'ne')} />
                  <Handle cursor="e-resize" position="top-1/2 -translate-y-1/2 -right-1.5" onPointerDown={(e) => startResize(e, box, 'e')} />
                  <Handle cursor="se-resize" position="-bottom-1.5 -right-1.5" onPointerDown={(e) => startResize(e, box, 'se')} />
                  <Handle cursor="s-resize" position="-bottom-1.5 left-1/2 -translate-x-1/2" onPointerDown={(e) => startResize(e, box, 's')} />
                  <Handle cursor="sw-resize" position="-bottom-1.5 -left-1.5" onPointerDown={(e) => startResize(e, box, 'sw')} />
                  <Handle cursor="w-resize" position="top-1/2 -translate-y-1/2 -left-1.5" onPointerDown={(e) => startResize(e, box, 'w')} />
                </>
              )}
            </div>
          );
        })}

        {/* Temporary Box During Drag-Create */}
        {dragState?.type === 'create' && (
          <div
            style={{
              left: `${Math.min(dragState.startX, dragState.currentX) * 100}%`,
              top: `${Math.min(dragState.startY, dragState.currentY) * 100}%`,
              width: `${Math.abs(dragState.currentX - dragState.startX) * 100}%`,
              height: `${Math.abs(dragState.currentY - dragState.startY) * 100}%`,
            }}
            className="absolute border-2 border-dashed border-yellow-400 bg-yellow-400/20 z-30 pointer-events-none"
          />
        )}
      </div>
    </div>
  );
}

function Handle({
  cursor,
  position,
  onPointerDown,
}: {
  cursor: string;
  position: string;
  onPointerDown: (e: React.PointerEvent) => void;
}) {
  return (
    <div
      onPointerDown={onPointerDown}
      style={{ cursor }}
      className={`absolute w-3 h-3 bg-white border-2 border-indigo-600 rounded-sm shadow-md hover:scale-125 transition-transform z-30 ${position}`}
    />
  );
}

function round4(val: number): number {
  return Math.round(val * 10000) / 10000;
}
