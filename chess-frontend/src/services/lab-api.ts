const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
const KEY = 'aura:lab-token';

export const labToken = {
  get: () => sessionStorage.getItem(KEY) || '',
  set: (token: string) => sessionStorage.setItem(KEY, token),
  clear: () => sessionStorage.removeItem(KEY),
};

export class LabError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}

export async function labRequest<T>(path: string, init?: { method?: string; body?: unknown; token?: string }): Promise<T> {
  const res = await fetch(`${BASE}/api/lab${path}`, {
    method: init?.method ?? (init?.body === undefined ? 'GET' : 'POST'),
    headers: { 'Content-Type': 'application/json', 'X-Admin-Token': init?.token ?? labToken.get() },
    body: init?.body === undefined ? undefined : JSON.stringify(init.body),
    signal: AbortSignal.timeout(60000),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new LabError(typeof data.detail === 'string' ? data.detail : `Request failed (${res.status}).`, res.status);
  }
  return res.json();
}
