import { apiClient } from './client';
import type { DatabaseHealth, SystemHealth } from './types';

export async function getHealth(): Promise<SystemHealth> {
  return apiClient<SystemHealth>('/health', {
    method: 'GET',
    requiresAuth: false,
  });
}

export async function getDbHealth(): Promise<DatabaseHealth> {
  return apiClient<DatabaseHealth>('/health/db', {
    method: 'GET',
    requiresAuth: false,
  });
}
