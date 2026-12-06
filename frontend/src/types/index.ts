export interface NormalizedBox {
  id: string;
  x: number;      // 0.0 to 1.0
  y: number;      // 0.0 to 1.0
  width: number;  // 0.0 to 1.0
  height: number; // 0.0 to 1.0
}

export interface UploadResponse {
  job_id: string;
  preview_url: string;
  original_width: number;
  original_height: number;
  boxes: NormalizedBox[];
}

export type HandleType = 'nw' | 'n' | 'ne' | 'e' | 'se' | 's' | 'sw' | 'w';

export type QualityPreset = '1080p' | '1440p' | '4k';

export interface ProcessSettings {
  quality_preset: QualityPreset;
  noise_level: 0 | 1 | 2 | 3;
}

export interface ExportedPanel {
  panel_index: number;
  id: string;
  filename: string;
  width: number;
  height: number;
  file_path: string;
  file_size: number;
  url: string;
}

export interface JobStatus {
  status: 'idle' | 'processing' | 'completed' | 'failed';
  progress: number;
  message?: string;
  output_files: ExportedPanel[];
  error?: string | null;
}
