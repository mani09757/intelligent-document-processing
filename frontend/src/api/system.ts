import { apiClient } from './client';

export interface SystemStatsResponse {
  documents: { total: number; by_status: Record<string, number> };
  chunks: { total: number };
  vectors: { total_in_index: number; user_vectors: number };
  storage: { total_bytes: number; total_mb: number };
  llm_ready: boolean;
}

export interface PipelineConfigResponse {
  extraction: { engine: string; ocr_enabled: boolean; ocr_available: boolean; ocr_language: string; ocr_dpi: number };
  chunking: { chunk_size: number; chunk_overlap: number };
  embedding: { model: string; dimension: number };
  retrieval: { method: string; top_k: number; similarity_threshold: number; context_tokens: number };
  llm: { model: string; context_size: number; max_new_tokens: number; temperature: number; threads: number };
}

export interface UserVectorsResponse {
  embedding_model: string;
  embedding_dimension: number;
  index_type: string;
  user_vector_count: number;
  documents: Array<{ document_id: string; filename: string; vector_count: number }>;
}


export interface SystemLogEvent {
  timestamp: string | null;
  document_id: string;
  filename: string;
  stage: string;
  level: 'info' | 'warning' | 'error';
  message: string;
}

export interface SystemLogsResponse {
  events: SystemLogEvent[];
}

export async function getSystemStats(): Promise<SystemStatsResponse> {
  return apiClient<SystemStatsResponse>('/api/v1/system/stats', { method: 'GET' });
}

export async function getPipelineConfig(): Promise<PipelineConfigResponse> {
  return apiClient<PipelineConfigResponse>('/api/v1/system/pipeline-config', {
    method: 'GET',
  });
}

export async function getUserVectors(documentId?: string): Promise<UserVectorsResponse> {
  const qs = documentId ? `?document_id=${encodeURIComponent(documentId)}` : '';
  return apiClient<UserVectorsResponse>(`/api/v1/system/vectors${qs}`, { method: 'GET' });
}

export async function getUserLogs(documentId?: string): Promise<SystemLogsResponse> {
  const qs = documentId ? `?document_id=${encodeURIComponent(documentId)}` : '';
  return apiClient<SystemLogsResponse>(`/api/v1/system/logs${qs}`, { method: 'GET' });
}
