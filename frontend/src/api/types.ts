export interface User {
  id: string;
  email: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
  expires_in_seconds: number;
}

export type DocumentStatus = 'pending' | 'processing' | 'completed' | 'failed';

export interface DocumentRead {
  id: string;
  filename: string;
  file_size: number;
  status: DocumentStatus;
  progress_stage?: string | null;
  chunk_count: number;
  upload_time: string;
  summary?: string | null;
  error_message?: string | null;
}

export interface DocumentChunkRead {
  id: string;
  chunk_index: number;
  page_number: number;
  text_content: string;
  char_count: number;
}

export interface DocumentChunksResponse {
  document_id: string;
  filename: string;
  chunk_count: number;
  chunks: DocumentChunkRead[];
}

export interface DocumentSummaryResponse {
  document_id: string;
  filename: string;
  summary: string;
  model_used: string;
  chunk_count: number;
}

export interface SourceChunk {
  document_id: string;
  filename: string;
  chunk_index: number;
  page_number: number;
  text: string;
  score: number;
}

export interface QueryTimingBreakdown {
  embedding_time_seconds?: number;
  retrieval_time_seconds?: number;
  context_construction_time_seconds?: number;
  inference_time_seconds?: number;
  total_time_seconds?: number;
  embedding?: number;
  retrieval?: number;
  context?: number;
  inference?: number;
  total?: number;
  [key: string]: number | undefined;
}

export interface QueryResponse {
  question: string;
  answer: string;
  sources: SourceChunk[];
  model_used: string;
  retrieved_chunks_count: number;
  processing_time_seconds: number;
  timing_breakdown?: QueryTimingBreakdown | null;
}

export interface SystemHealth {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export interface DatabaseHealth {
  status: string;
  database: string;
}

export interface ApiError {
  error?: string;
  detail?: string | Array<{ msg: string; loc: string[] }>;
  error_code?: string;
  retry_after?: number;
}
