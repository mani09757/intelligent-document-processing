import { apiClient, apiFetch } from './client';
import type {
  DocumentRead,
  DocumentChunksResponse,
  DocumentSummaryResponse,
} from './types';

export interface PageTextItem {
  page_number: number;
  text: string;
  ocr_used: boolean;
}

export interface DocumentPagesResponse {
  document_id: string;
  filename: string;
  page_count: number;
  ocr_pages_count: number;
  pages: PageTextItem[];
}

export interface DeleteDocumentResponse {
  document_id: string;
  deleted: boolean;
  removed_vectors: number;
  file_deleted: boolean;
}

export const MAX_PDF_UPLOAD_BYTES = 10 * 1024 * 1024;

export function validatePdfFile(file: File, maxBytes: number = MAX_PDF_UPLOAD_BYTES): string | null {
  if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
    return 'Invalid file format. Only PDF documents (.pdf) are supported.';
  }
  if (file.size > maxBytes) {
    const maxMb = (maxBytes / (1024 * 1024)).toFixed(0);
    return `File size (${(file.size / 1024 / 1024).toFixed(1)} MB) exceeds ${maxMb} MB maximum limit.`;
  }
  return null;
}

export async function listDocuments(search?: string): Promise<DocumentRead[]> {
  const params = new URLSearchParams();
  if (search && search.trim()) {
    params.set('search', search.trim());
  }
  const queryString = params.toString();
  return apiClient<DocumentRead[]>(`/api/v1/documents${queryString ? `?${queryString}` : ''}`, { method: 'GET' });
}

export async function getDocumentDetails(docId: string): Promise<DocumentRead> {
  return apiClient<DocumentRead>(`/api/v1/documents/${encodeURIComponent(docId)}`, { method: 'GET' });
}

export async function getDocumentChunks(docId: string): Promise<DocumentChunksResponse> {
  return apiClient<DocumentChunksResponse>(`/api/v1/documents/${encodeURIComponent(docId)}/chunks`, { method: 'GET' });
}

export async function reprocessDocument(docId: string): Promise<DocumentRead> {
  return apiClient<DocumentRead>(`/api/v1/documents/${encodeURIComponent(docId)}/reprocess`, { method: 'POST' });
}

export async function getDocumentPages(docId: string): Promise<DocumentPagesResponse> {
  return apiClient<DocumentPagesResponse>(`/api/v1/documents/${encodeURIComponent(docId)}/pages`, { method: 'GET' });
}

export async function fetchDocumentPdfBytes(docId: string): Promise<ArrayBuffer> {
  const response = await apiFetch(`/api/v1/documents/${encodeURIComponent(docId)}/pdf`, {
    method: 'GET',
    headers: { Accept: 'application/pdf' },
  });
  return response.arrayBuffer();
}

export async function uploadDocument(file: File): Promise<DocumentRead> {
  const formData = new FormData();
  formData.append('file', file);
  return apiClient<DocumentRead>('/api/v1/documents/upload', {
    method: 'POST',
    body: formData,
  });
}

export async function deleteDocument(docId: string): Promise<DeleteDocumentResponse> {
  return apiClient<DeleteDocumentResponse>(`/api/v1/documents/${encodeURIComponent(docId)}`, {
    method: 'DELETE',
  });
}

export async function summarizeDocument(
  docId: string,
  forceRefresh: boolean = false
): Promise<DocumentSummaryResponse> {
  return apiClient<DocumentSummaryResponse>(
    `/api/v1/documents/${encodeURIComponent(docId)}/summarize?force_refresh=${forceRefresh}`,
    { method: 'POST' }
  );
}
