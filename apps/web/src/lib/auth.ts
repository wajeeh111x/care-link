function getApiUrl(): string {
  if (import.meta.env.DEV) {
    return `${window.location.protocol}//${window.location.hostname}:8000/api/v1`;
  }

  const url = import.meta.env.PUBLIC_API_URL;
  if (!url) throw new Error("API URL is not configured");
  return url.replace(/\/+$/, "");
}

export type UserRole = "patient" | "doctor" | "admin";

export interface AuthUser {
  id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

let accessToken: string | null = null;
let accessTokenExpiresAt = 0;
let refreshPromise: Promise<void> | null = null;
let sessionRestore: Promise<AuthUser> | null = null;
let currentUser: AuthUser | null = null;
let signInRedirectStarted = false;
const pendingTokenRequests = new Map<string, (token: string | null, expiresAt: number | null) => void>();
const refreshChannel =
  typeof window !== "undefined" && typeof BroadcastChannel !== "undefined"
    ? new BroadcastChannel("carelink-auth")
    : null;

function hasUsableAccessToken(): boolean {
  return Boolean(accessToken && accessTokenExpiresAt > Date.now() + 5_000);
}

function publishRefresh(result: TokenResponse): void {
  accessToken = result.access_token;
  accessTokenExpiresAt = Date.now() + result.expires_in * 1_000;
  try {
    refreshChannel?.postMessage({
      type: "refresh-complete",
      token: accessToken,
      expiresAt: accessTokenExpiresAt,
    });
  } catch {
    // The current tab retains its token. Web Locks still serialize rotations.
  }
}

refreshChannel?.addEventListener("message", (event: MessageEvent<{
  type?: string; token?: string; expiresAt?: number; requestId?: string;
}>) => {
  const message = event.data;
  if (message?.type === "refresh-complete" && typeof message.token === "string" &&
    typeof message.expiresAt === "number" && message.expiresAt > Date.now() + 5_000) {
    accessToken = message.token;
    accessTokenExpiresAt = message.expiresAt;
  } else if (message?.type === "refresh-token-request" && hasUsableAccessToken() && accessToken) {
    refreshChannel?.postMessage({
      type: "refresh-token-response", requestId: message.requestId,
      token: accessToken, expiresAt: accessTokenExpiresAt,
    });
  } else if (message?.type === "refresh-token-response" && message.requestId) {
    const resolver = pendingTokenRequests.get(message.requestId);
    if (resolver && typeof message.token === "string" && typeof message.expiresAt === "number" &&
      message.expiresAt > Date.now() + 5_000) resolver(message.token, message.expiresAt);
  }
});

async function requestTokenFromOtherTabs(): Promise<boolean> {
  if (!refreshChannel) return false;
  const requestId = `${Date.now()}-${Math.random()}`;
  const result = await new Promise<{ token: string; expiresAt: number } | null>((resolve) => {
    const timeout = window.setTimeout(() => {
      pendingTokenRequests.delete(requestId);
      resolve(null);
    }, 50);
    pendingTokenRequests.set(requestId, (token, expiresAt) => {
      window.clearTimeout(timeout);
      pendingTokenRequests.delete(requestId);
      resolve(token && expiresAt ? { token, expiresAt } : null);
    });
    try {
      refreshChannel.postMessage({ type: "refresh-token-request", requestId });
    } catch {
      pendingTokenRequests.delete(requestId);
      window.clearTimeout(timeout);
      resolve(null);
    }
  });
  if (result) {
    accessToken = result.token;
    accessTokenExpiresAt = result.expiresAt;
    return true;
  }
  return false;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(`${getApiUrl()}${path}`, {
    ...options,
    credentials: "include",
    cache: "no-store",
    signal: options.signal ?? AbortSignal.timeout(15_000),
    headers,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new ApiError(
      typeof error.detail === "string" ? error.detail : "Request failed",
      response.status,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function browserLockManager(): LockManager | undefined {
  return typeof navigator !== "undefined" ? navigator.locks : undefined;
}

async function refreshWithBrowserLock(): Promise<void> {
  const locks = browserLockManager();
  if (!locks) {
    throw new Error("Secure session refresh requires browser Web Locks. Use a supported browser to continue.");
  }
  await locks.request("carelink-refresh", async () => {
    if (hasUsableAccessToken()) return;
    if (await requestTokenFromOtherTabs()) return;
    const result = await request<TokenResponse>("/auth/refresh", { method: "POST" });
    publishRefresh(result);
  });
}

export async function refresh(): Promise<void> {
  if (refreshPromise) return refreshPromise;
  refreshPromise = refreshWithBrowserLock().catch((error: unknown) => {
    accessToken = null;
    accessTokenExpiresAt = 0;
    throw error;
  });
  try {
    await refreshPromise;
  } finally {
    refreshPromise = null;
  }
}

function clearLocalSession(): void {
  accessToken = null;
  accessTokenExpiresAt = 0;
  currentUser = null;
}

function redirectToSignIn(): void {
  if (typeof window === "undefined") return;
  if (window.location.pathname === "/login" || signInRedirectStarted) return;
  signInRedirectStarted = true;
  const next = `${window.location.pathname}${window.location.search}`;
  window.location.assign(`/login?next=${encodeURIComponent(next)}`);
}

async function fetchCurrentUser(): Promise<AuthUser> {
  return request<AuthUser>("/auth/me", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export async function getCurrentUser(): Promise<AuthUser> {
  if (!hasUsableAccessToken()) await refresh();
  try {
    currentUser = await fetchCurrentUser();
    return currentUser;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearLocalSession();
      await refresh();
      currentUser = await fetchCurrentUser();
      return currentUser;
    }
    throw error;
  }
}

export function restoreSession(): Promise<AuthUser> {
  if (currentUser && hasUsableAccessToken()) return Promise.resolve(currentUser);
  if (!hasUsableAccessToken()) currentUser = null;
  if (!sessionRestore) {
    sessionRestore = getCurrentUser()
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) {
          clearLocalSession();
          redirectToSignIn();
          throw new ApiError("Your session expired. Please sign in again.", 401);
        }
        throw error;
      })
      .finally(() => { sessionRestore = null; });
  }
  return sessionRestore;
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  try {
    await restoreSession();
    const makeOptions = (): RequestInit => {
      const headers = new Headers(options.headers);
      headers.set("Authorization", `Bearer ${accessToken}`);
      return { ...options, headers };
    };
    try {
      return await request<T>(path, makeOptions());
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error;
      clearLocalSession();
      await refresh();
      return await request<T>(path, makeOptions());
    }
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearLocalSession();
      redirectToSignIn();
      throw new ApiError("Your session expired. Please sign in again.", 401);
    }
    throw error;
  }
}

export function publicApiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  return request<T>(path, options);
}

export async function login(email: string, password: string): Promise<AuthUser> {
  clearLocalSession();
  const result = await request<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  accessToken = result.access_token;
  accessTokenExpiresAt = Date.now() + result.expires_in * 1_000;
  return getCurrentUser();
}

export function register(data: Record<string, unknown>): Promise<unknown> {
  return request("/auth/register", { method: "POST", body: JSON.stringify(data) });
}

export async function logout(): Promise<void> {
  if (refreshPromise) await refreshPromise.catch(() => undefined);
  try {
    await request("/auth/logout", { method: "POST" });
  } finally {
    clearLocalSession();
  }
}
