import { apiClient, apiFetch } from './client';
import type { QueryResponse, SourceChunk } from './types';

export interface AskQuestionPayload {
  question: string;
  document_id?: string | null;
  top_k?: number;
}

export interface StreamCallbacks {
  signal?: AbortSignal;
  onRetrieval?: (payload: { mode: string; sources: SourceChunk[]; model_used: string }) => void;
  onToken?: (text: string) => void;
  onDone?: (response: QueryResponse) => void;
}

export async function askQuestion(payload: AskQuestionPayload): Promise<QueryResponse> {
  return apiClient<QueryResponse>('/api/v1/query/ask', {
    method: 'POST',
    body: JSON.stringify({
      question: payload.question,
      document_id: payload.document_id || null,
      top_k: payload.top_k ?? 6,
    }),
  });
}

export async function askQuestionStream(
  payload: AskQuestionPayload,
  callbacks: StreamCallbacks
): Promise<QueryResponse | null> {
  const response = await apiFetch('/api/v1/query/ask/stream', {
    method: 'POST',
    headers: { Accept: 'text/event-stream' },
    signal: callbacks.signal,
    body: JSON.stringify({
      question: payload.question,
      document_id: payload.document_id || null,
      top_k: payload.top_k ?? 6,
    }),
  });

  if (!response.body) {
    return askQuestion(payload);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalResp: QueryResponse | null = null;

  const processEventBlock = (block: string) => {
    for (const rawLine of block.split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line.startsWith('data:')) continue;
      const jsonStr = line.slice(5).trim();
      if (!jsonStr) continue;
      const event = JSON.parse(jsonStr) as {
        type: 'retrieval' | 'token' | 'done' | 'error';
        mode?: string;
        sources?: SourceChunk[];
        model_used?: string;
        text?: string;
        error?: string;
        response?: QueryResponse;
      };
      if (event.type === 'error') {
        throw new Error(event.error || 'Streaming inference error');
      } else if (event.type === 'retrieval' && callbacks.onRetrieval) {
        callbacks.onRetrieval({
          mode: event.mode || 'generative',
          sources: event.sources || [],
          model_used: event.model_used || '',
        });
      } else if (event.type === 'token' && event.text && callbacks.onToken) {
        callbacks.onToken(event.text);
      } else if (event.type === 'done' && event.response) {
        finalResp = event.response;
        callbacks.onDone?.(event.response);
      }
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || '';
    for (const block of blocks) {
      processEventBlock(block);
    }
  }
  if (buffer.trim()) {
    processEventBlock(buffer);
  }

  return finalResp;
}
