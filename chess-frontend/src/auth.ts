import { API_BASE } from './services/api-config';
export { API_BASE } from './services/api-config';
const TOKEN_KEY = 'aura_session_token';
export type Account = { user_id: string; username: string };

export function getToken() { return localStorage.getItem(TOKEN_KEY); }
export function clearAccount() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem('aura_user_id');
  localStorage.removeItem('aura_username');
  window.dispatchEvent(new Event('aura:account-changed'));
}
export function saveAccount(account: Account & { token: string }) {
  localStorage.setItem(TOKEN_KEY, account.token);
  localStorage.setItem('aura_user_id', account.user_id);
  localStorage.setItem('aura_username', account.username);
  window.dispatchEvent(new Event('aura:account-changed'));
}
export async function authRequest(path: string, body?: unknown) {
  const response = await fetch(`${API_BASE}/api/auth/${path}`, {
    method: body ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', ...(getToken() ? { Authorization: `Bearer ${getToken()}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || 'Account request failed.');
  }
  return response.status === 204 ? null : response.json();
}

// Existing feature APIs all call fetch. Attach the session to only our API origin.
const nativeFetch = window.fetch.bind(window);
window.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
  const url = new URL(input instanceof Request ? input.url : String(input), window.location.href);
  if (url.origin !== new URL(API_BASE || window.location.origin, window.location.origin).origin || !url.pathname.startsWith('/api/') || url.pathname.startsWith('/api/auth/')) {
    return nativeFetch(input, init);
  }
  const headers = new Headers(input instanceof Request ? input.headers : undefined);
  new Headers(init?.headers).forEach((value, key) => headers.set(key, value));
  const token = getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  return nativeFetch(input, { ...init, headers });
};
