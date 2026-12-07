import { apiClient, apiFetch, setStoredToken, setStoredUserEmail } from './client';
import type { AuthToken, User } from './types';

export interface RegisterPayload {
  email: string;
  password: string;
}

export interface LoginPayload {
  username: string;
  password: string;
}

export async function login(payload: LoginPayload): Promise<AuthToken> {
  const formData = new URLSearchParams();
  formData.append('username', payload.username);
  formData.append('password', payload.password);

  const response = await apiFetch('/api/v1/auth/token', {
    method: 'POST',
    requiresAuth: false,
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: formData.toString(),
  });

  const tokenData: AuthToken = await response.json();
  setStoredToken(tokenData.access_token);
  setStoredUserEmail(payload.username);
  return tokenData;
}

export async function register(payload: RegisterPayload): Promise<User> {
  return apiClient<User>('/api/v1/auth/register', {
    method: 'POST',
    requiresAuth: false,
    body: JSON.stringify(payload),
  });
}
