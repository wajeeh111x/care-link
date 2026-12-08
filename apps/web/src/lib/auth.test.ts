import { afterEach, describe, expect, it, vi } from 'vitest';

const user = {
  id: 'patient-1', email: 'patient@example.test', role: 'patient',
  is_active: true, created_at: '2026-12-08T00:00:00Z',
};
const page = { items: [], page: 1, page_size: 20, total: 0 };

class FakeBroadcastChannel {
  static channels = new Set<FakeBroadcastChannel>();
  listeners = new Set<(event: MessageEvent) => void>();
  constructor() { FakeBroadcastChannel.channels.add(this); }
  addEventListener(_type: string, listener: (event: MessageEvent) => void): void { this.listeners.add(listener); }
  removeEventListener(_type: string, listener: (event: MessageEvent) => void): void { this.listeners.delete(listener); }
  postMessage(data: unknown): void {
    queueMicrotask(() => {
      for (const channel of FakeBroadcastChannel.channels) {
        if (channel === this) continue;
        for (const listener of channel.listeners) listener({ data } as MessageEvent);
      }
    });
  }
}

function response(value: unknown, status = 200): Response {
  return new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
}

function setupBrowser(withLocks = true): void {
  const values = new Map<string, string>();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => { values.set(key, value); },
    removeItem: (key: string) => { values.delete(key); },
  });
  FakeBroadcastChannel.channels.clear();
  vi.stubGlobal('BroadcastChannel', FakeBroadcastChannel);
  vi.stubGlobal('window', {
    location: { protocol: 'http:', hostname: '127.0.0.1', pathname: '/patient/appointments', search: '', assign: vi.fn() },
    setTimeout,
    clearTimeout,
  });
  let tail = Promise.resolve();
  vi.stubGlobal('navigator', withLocks ? {
    locks: {
      request: (_name: string, callback: () => Promise<void>) => {
        const operation = tail.then(callback);
        tail = operation.catch(() => undefined);
        return operation;
      },
    },
  } : {});
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
  vi.restoreAllMocks();
});

describe('authenticated appointment API session restoration', () => {
  it('keeps login credentials in the request body and reuses the returned JWT for appointments', async () => {
    setupBrowser();
    const calls: Array<{ url: string; init?: RequestInit }> = [];
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      calls.push({ url, init });
      if (url.endsWith('/auth/login')) return response({ access_token: 'login-access', token_type: 'bearer', expires_in: 900 });
      if (url.endsWith('/auth/me')) return response(user);
      if (url.endsWith('/appointments')) return response(page);
      throw new Error(`Unexpected request ${url}`);
    }));
    const auth = await import('./auth');

    await auth.login('patient@example.test', 'synthetic-password');
    await auth.apiRequest('/appointments');

    expect(calls.map(({ url }) => url)).toEqual([
      'http://127.0.0.1:8000/api/v1/auth/login',
      'http://127.0.0.1:8000/api/v1/auth/me',
      'http://127.0.0.1:8000/api/v1/appointments',
    ]);
    expect(calls[0].init?.credentials).toBe('include');
    expect(JSON.parse(String(calls[0].init?.body))).toEqual({ email: 'patient@example.test', password: 'synthetic-password' });
    expect(new Headers(calls[2].init?.headers).get('Authorization')).toBe('Bearer login-access');
  });

  it('restores a session before requesting protected appointments with cookie credentials', async () => {
    setupBrowser();
    const calls: Array<{ url: string; init?: RequestInit }> = [];
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      calls.push({ url, init });
      if (url.endsWith('/auth/refresh')) return response({ access_token: 'access-one', token_type: 'bearer', expires_in: 900 });
      if (url.endsWith('/auth/me')) return response(user);
      if (url.endsWith('/appointments?page_size=50')) return response(page);
      throw new Error(`Unexpected request ${url}`);
    }));

    const auth = await import('./auth');
    const result = await auth.apiRequest<typeof page>('/appointments?page_size=50');

    expect(result.total).toBe(0);
    expect(calls.map(({ url }) => url)).toEqual([
      'http://127.0.0.1:8000/api/v1/auth/refresh',
      'http://127.0.0.1:8000/api/v1/auth/me',
      'http://127.0.0.1:8000/api/v1/appointments?page_size=50',
    ]);
    expect(calls[0].init?.credentials).toBe('include');
    expect(new Headers(calls[2].init?.headers).get('Authorization')).toBe('Bearer access-one');
  });

  it('serializes simultaneous tabs through Web Locks and hands off the current access token', async () => {
    setupBrowser();
    let enteredRefresh!: () => void;
    const refreshEntered = new Promise<void>((resolve) => { enteredRefresh = resolve; });
    let releaseRefresh!: () => void;
    const refreshGate = new Promise<void>((resolve) => { releaseRefresh = resolve; });
    let refreshCount = 0;
    const calls: Array<{ url: string; init?: RequestInit }> = [];
    vi.stubGlobal('fetch', vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
      const url = String(input);
      calls.push({ url, init });
      if (url.endsWith('/auth/refresh')) {
        refreshCount += 1;
        enteredRefresh();
        await refreshGate;
        return response({ access_token: 'rotated-access', token_type: 'bearer', expires_in: 900 });
      }
      if (url.endsWith('/auth/me')) return response(user);
      if (url.endsWith('/appointments')) return response(page);
      throw new Error(`Unexpected request ${url}`);
    }));

    const firstTab = await import('./auth');
    const first = firstTab.apiRequest<typeof page>('/appointments');
    await refreshEntered;
    vi.resetModules();
    const secondTab = await import('./auth');
    const second = secondTab.apiRequest<typeof page>('/appointments');
    releaseRefresh();
    await Promise.all([first, second]);

    expect(refreshCount).toBe(1);
    expect(calls.filter(({ url }) => url.endsWith('/appointments'))).toHaveLength(2);
    expect(calls.filter(({ url }) => url.endsWith('/appointments')).every(({ init }) =>
      new Headers(init?.headers).get('Authorization') === 'Bearer rotated-access')).toBe(true);
  });

  it('redirects expired sessions to sign-in without exposing token or cookie values', async () => {
    setupBrowser();
    const assign = vi.mocked(window.location.assign);
    vi.stubGlobal('fetch', vi.fn(async () => response({ detail: 'Authentication failed' }, 401)));
    const auth = await import('./auth');

    await expect(auth.apiRequest('/appointments')).rejects.toMatchObject({ status: 401 });
    expect(assign).toHaveBeenCalledWith('/login?next=%2Fpatient%2Fappointments');
  });

  it('redirects protected workspace session restoration when refresh is unavailable', async () => {
    setupBrowser();
    const assign = vi.mocked(window.location.assign);
    vi.stubGlobal('fetch', vi.fn(async () => response({ detail: 'Authentication failed' }, 401)));
    const auth = await import('./auth');

    await expect(auth.restoreSession()).rejects.toMatchObject({ status: 401 });
    expect(assign).toHaveBeenCalledWith('/login?next=%2Fpatient%2Fappointments');
  });

  it('fails closed without Web Locks rather than racing a refresh cookie across tabs', async () => {
    setupBrowser(false);
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    const auth = await import('./auth');

    await expect(auth.restoreSession()).rejects.toThrow(/requires browser Web Locks/);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
