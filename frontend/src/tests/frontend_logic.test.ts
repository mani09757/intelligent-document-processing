import test from 'node:test';
import assert from 'node:assert/strict';

// Mock localStorage for Node environment
class MockLocalStorage {
  private store: Map<string, string> = new Map();
  getItem(key: string): string | null {
    return this.store.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.store.set(key, value);
  }
  removeItem(key: string): void {
    this.store.delete(key);
  }
  clear(): void {
    this.store.clear();
  }
}

// Attach mock localStorage to global if missing
if (typeof globalThis.localStorage === 'undefined') {
  (globalThis as unknown as { localStorage: MockLocalStorage }).localStorage = new MockLocalStorage();
}

// Import client functions
import {
  ApiClientError,
  getStoredToken,
  setStoredToken,
  removeStoredToken,
  getStoredUserEmail,
  setStoredUserEmail,
} from '../api/client.ts';

test('ApiClientError carries status, code, and retry-after details', () => {
  const err = new ApiClientError('Rate limit exceeded', 429, 'RATE_LIMIT_EXCEEDED', 30, { retry_after: 30 });
  assert.strictEqual(err.message, 'Rate limit exceeded');
  assert.strictEqual(err.status, 429);
  assert.strictEqual(err.errorCode, 'RATE_LIMIT_EXCEEDED');
  assert.strictEqual(err.retryAfter, 30);
  assert.strictEqual(err.name, 'ApiClientError');
});

test('Session token storage and user email persistence', () => {
  removeStoredToken();
  assert.strictEqual(getStoredToken(), null);
  assert.strictEqual(getStoredUserEmail(), null);

  setStoredToken('test-jwt-token-123');
  setStoredUserEmail('tester@idp.internal');

  assert.strictEqual(getStoredToken(), 'test-jwt-token-123');
  assert.strictEqual(getStoredUserEmail(), 'tester@idp.internal');

  removeStoredToken();
  assert.strictEqual(getStoredToken(), null);
  assert.strictEqual(getStoredUserEmail(), null);
});

test('Document progress stage string formatting', () => {
  const formatStage = (status: string, stage?: string | null): string => {
    if (status === 'processing' && stage) {
      return stage.replace(/_/g, ' ');
    }
    return status;
  };

  assert.strictEqual(formatStage('completed', 'ready'), 'completed');
  assert.strictEqual(formatStage('processing', 'extracting_text'), 'extracting text');
  assert.strictEqual(formatStage('processing', 'ocr_processing'), 'ocr processing');
  assert.strictEqual(formatStage('processing', 'embedding'), 'embedding');
  assert.strictEqual(formatStage('failed', 'error'), 'failed');
  assert.strictEqual(formatStage('pending', null), 'pending');
});

test('Timing bar latency percentages sum accurately', () => {
  const computePercentages = (timing: {
    embedding: number;
    retrieval: number;
    context: number;
    inference: number;
  }) => {
    const embedMs = timing.embedding * 1000;
    const retrievalMs = timing.retrieval * 1000;
    const contextMs = timing.context * 1000;
    const inferenceMs = timing.inference * 1000;
    const totalMs = embedMs + retrievalMs + contextMs + inferenceMs;

    const embedPct = (embedMs / totalMs) * 100;
    const retrievalPct = (retrievalMs / totalMs) * 100;
    const contextPct = (contextMs / totalMs) * 100;
    const inferencePct = (inferenceMs / totalMs) * 100;

    return { totalMs, sumPct: embedPct + retrievalPct + contextPct + inferencePct };
  };

  const res = computePercentages({
    embedding: 0.05,
    retrieval: 0.02,
    context: 0.01,
    inference: 0.42,
  });

  assert.strictEqual(res.totalMs, 500);
  assert.ok(Math.abs(res.sumPct - 100) < 0.001);
});
