import type { ApiError } from './types';

const TOKEN_KEY = 'idp_access_token';
const USER_EMAIL_KEY = 'idp_user_email';

export class ApiClientError extends Error {
  status: number;
  errorCode?: string;
  retryAfter?: number;
  details?: unknown;

  constructor(message: string, status: number, errorCode?: string, retryAfter?: number, details?: unknown) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.errorCode = errorCode;
    this.retryAfter = retryAfter;
    this.details = details;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function removeStoredToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_EMAIL_KEY);
}

export function getStoredUserEmail(): string | null {
  return localStorage.getItem(USER_EMAIL_KEY);
}

export function setStoredUserEmail(email: string): void {
  localStorage.setItem(USER_EMAIL_KEY, email);
}

export interface RequestOptions extends RequestInit {
  requiresAuth?: boolean;
}

export async function apiFetch(endpoint: string, options: RequestOptions = {}): Promise<Response> {
  const { requiresAuth = true, headers: customHeaders, ...restOptions } = options;
  const headers = new Headers(customHeaders);

  if (requiresAuth) {
    const token = getStoredToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }

  if (!headers.has('Accept')) {
    headers.set('Accept', 'application/json');
  }

  if (
    !(restOptions.body instanceof FormData) &&
    !(restOptions.body instanceof URLSearchParams) &&
    !headers.has('Content-Type') &&
    restOptions.body
  ) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(endpoint, { ...restOptions, headers });

  if (response.status === 401 && requiresAuth) {
    removeStoredToken();
    window.dispatchEvent(new CustomEvent('auth:expired'));
    throw new ApiClientError('Session expired or unauthorized. Please log in again.', 401, 'UNAUTHORIZED');
  }

  if (!response.ok) {
    const retryHeader = response.headers.get('Retry-After');
    let retryAfter = retryHeader ? parseInt(retryHeader, 10) : undefined;
    let errorData: ApiError = {};
    try {
      errorData = await response.json();
    } catch {
      // non-JSON response body
    }
    if (typeof errorData.retry_after === 'number') {
      retryAfter = errorData.retry_after;
    }

    let message = response.status === 429
      ? 'Rate limit exceeded. Please wait a moment before trying again.'
      : `Request failed (${response.status})`;
    if (errorData.error) {
      message = errorData.error;
    } else if (typeof errorData.detail === 'string') {
      message = errorData.detail;
    } else if (Array.isArray(errorData.detail)) {
      message = errorData.detail.map((d) => d.msg).join(', ');
    }

    throw new ApiClientError(
      message,
      response.status,
      errorData.error_code || (response.status === 429 ? 'RATE_LIMIT_EXCEEDED' : 'API_ERROR'),
      retryAfter,
      errorData
    );
  }

  return response;
}

export async function apiClient<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const response = await apiFetch(endpoint, options);
  if (response.status === 204) {
    return {} as T;
  }
  return response.json();
}
