import { useState, useRef, useCallback } from 'react';
import { askQuestionStream } from '../api/query';
import type { DocumentRead, QueryResponse, SourceChunk } from '../api/types';

interface UseRagQueryOptions {
  selectedDoc: DocumentRead | null;
  onQueryComplete: (
    latencyMs: number,
    modelUsed: string,
    question?: string,
    totalMs?: number,
    timing?: Record<string, number | undefined>
  ) => void;
}

export function useRagQuery({ selectedDoc, onQueryComplete }: UseRagQueryOptions) {
  const [question, setQuestion] = useState('');
  const [scopeToDoc, setScopeToDoc] = useState<boolean>(true);
  const [topK, setTopK] = useState<number>(6);
  const [loading, setLoading] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const [streamSources, setStreamSources] = useState<SourceChunk[]>([]);
  const [streamMode, setStreamMode] = useState<string | null>(null);
  const [ttftMs, setTtftMs] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [queryResponse, setQueryResponse] = useState<QueryResponse | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const abortRef = useRef<AbortController | null>(null);
  const activeDocId = scopeToDoc && selectedDoc ? selectedDoc.id : null;

  const handleStop = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setLoading(false);
  }, []);

  const resetQuery = useCallback(() => {
    setQueryResponse(null);
    setStreamingText('');
    setStreamSources([]);
    setStreamMode(null);
    setTtftMs(null);
    setErrorMsg(null);
  }, []);

  const handleAsk = useCallback(async () => {
    const qTrim = question.trim();
    if (!qTrim || loading) return;

    if (qTrim.length < 3) {
      setErrorMsg('Question must be at least 3 characters.');
      return;
    }

    if (scopeToDoc && selectedDoc && selectedDoc.status !== 'completed') {
      setErrorMsg(
        `Document '${selectedDoc.filename}' is currently ${selectedDoc.status}. Please wait until processing completes, or uncheck document scope.`
      );
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setErrorMsg(null);
    setElapsedSeconds(0);
    setStreamingText('');
    setStreamSources([]);
    setStreamMode(null);
    setTtftMs(null);
    setQueryResponse(null);

    const startTime = performance.now();
    let firstTokenRecorded = false;
    let receivedDone = false;
    const timer = setInterval(() => {
      setElapsedSeconds(parseFloat(((performance.now() - startTime) / 1000).toFixed(1)));
    }, 100);

    try {
      const finalRes = await askQuestionStream(
        { question: qTrim, document_id: activeDocId, top_k: topK },
        {
          signal: controller.signal,
          onRetrieval: (ev) => {
            setStreamSources(ev.sources || []);
            setStreamMode(ev.mode);
          },
          onToken: (tok) => {
            if (!firstTokenRecorded) {
              firstTokenRecorded = true;
              setTtftMs(Math.round(performance.now() - startTime));
            }
            setStreamingText((prev) => prev + tok);
          },
          onDone: (resp) => {
            receivedDone = true;
            setQueryResponse(resp);
            setStreamingText('');
            onQueryComplete(
              resp.processing_time_seconds * 1000,
              resp.model_used,
              qTrim,
              resp.processing_time_seconds * 1000,
              resp.timing_breakdown ?? undefined
            );
          },
        }
      );
      if (finalRes && !receivedDone) {
        setQueryResponse(finalRes);
        onQueryComplete(
          finalRes.processing_time_seconds * 1000,
          finalRes.model_used,
          qTrim,
          finalRes.processing_time_seconds * 1000,
          finalRes.timing_breakdown ?? undefined
        );
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        setErrorMsg('Generation stopped.');
      } else if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Failed to process RAG question.');
      }
    } finally {
      clearInterval(timer);
      abortRef.current = null;
      setLoading(false);
    }
  }, [question, loading, scopeToDoc, selectedDoc, activeDocId, topK, onQueryComplete]);

  return {
    question,
    setQuestion,
    scopeToDoc,
    setScopeToDoc,
    topK,
    setTopK,
    loading,
    streamingText,
    streamSources,
    streamMode,
    ttftMs,
    errorMsg,
    queryResponse,
    elapsedSeconds,
    handleAsk,
    handleStop,
    resetQuery,
  };
}
