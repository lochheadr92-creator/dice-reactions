import { API, BACKEND_URL } from './theme';

export const privateTestEnabled = process.env.EXPO_PUBLIC_STATEBOUND_PRIVATE_TEST === '1';
export const hasSecureTestBackend = /^https:\/\/[a-z0-9.-]+(?::[0-9]+)?$/i.test(BACKEND_URL);
const accessHeader = 'X-Statebound-Test-Key';
let unlockedKey = '';

export async function unlockPrivateTest(input: string, signal?: AbortSignal): Promise<'ok' | 'invalid' | 'unavailable'> {
  if (!privateTestEnabled || !hasSecureTestBackend) return 'unavailable';
  const key = input.trim();
  if (!/^[A-Za-z0-9_-]{32,128}$/.test(key)) return 'invalid';
  try {
    const response = await fetch(`${API}/setup/capabilities`, {
      headers: { [accessHeader]: key }, signal, redirect: 'error',
    });
    if (response.status === 401) return 'invalid';
    if (!response.ok) return 'unavailable';
    unlockedKey = key;
    return 'ok';
  } catch {
    return 'unavailable';
  }
}

export function apiFetch(url: string, init?: RequestInit): Promise<Response> {
  if (!privateTestEnabled) return fetch(url, init);
  if (!hasSecureTestBackend || !unlockedKey || !url.startsWith(`${API}/`)) {
    return Promise.reject(new Error('Unlock the private Statebound test first.'));
  }
  const headers = new Headers(init?.headers);
  headers.set(accessHeader, unlockedKey);
  return fetch(url, { ...init, headers, redirect: 'error' });
}
