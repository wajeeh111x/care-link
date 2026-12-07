function getApiUrl(): string {
  if (import.meta.env.DEV) {
    return `${window.location.protocol}//${window.location.hostname}:8000/api/v1`;
  }

  const url = import.meta.env.PUBLIC_API_URL;

  if (!url) {
    throw new Error("API URL is not configured");
  }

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
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let accessToken: string | null = null;
let refreshPromise: Promise<void> | null = null;
const refreshChannel = typeof BroadcastChannel === "undefined"
  ? null
  : new BroadcastChannel("carelink-auth");
const refreshLockKey = "carelink-refresh-lock";

async function refreshAcrossTabs(): Promise<void> {
  if (!refreshChannel) {
    const result = await request<TokenResponse>("/auth/refresh", { method: "POST" });
    accessToken = result.access_token;
    return;
  }
  const browserLocks = (navigator as Navigator & {
    locks?: { request<T>(name: string, callback: () => Promise<T>): Promise<T> };
  }).locks;
  if (browserLocks) {
    await browserLocks.request("carelink-refresh", async () => {
      const result = await request<TokenResponse>("/auth/refresh", { method: "POST" });
      accessToken = result.access_token;
      refreshChannel.postMessage({ type: "refresh-complete", token: accessToken });
    });
    return;
  }
  const owner = `${Date.now()}-${Math.random()}`;
  const expires = Date.now() + 15_000;
  const current = localStorage.getItem(refreshLockKey);
  if (!current || Number(current.split(":")[1]) < Date.now()) {
    localStorage.setItem(refreshLockKey, `${owner}:${expires}`);
  }
  if (localStorage.getItem(refreshLockKey)?.startsWith(`${owner}:`)) {
    try {
      const result = await request<TokenResponse>("/auth/refresh", { method: "POST" });
      accessToken = result.access_token;
      refreshChannel?.postMessage({ type: "refresh-complete", token: accessToken });
    } finally {
      if (localStorage.getItem(refreshLockKey)?.startsWith(`${owner}:`)) {
        localStorage.removeItem(refreshLockKey);
      }
    }
    return;
  }
  await new Promise<void>((resolve, reject) => {
    const timeout = window.setTimeout(() => {
      refreshChannel?.removeEventListener("message", listener);
      reject(new Error("Refresh coordination timed out"));
    }, 15_000);
    const listener = (event: MessageEvent) => {
      if (event.data?.type !== "refresh-complete") return;
      window.clearTimeout(timeout);
      refreshChannel?.removeEventListener("message", listener);
      accessToken = event.data.token;
      resolve();
    };
    refreshChannel?.addEventListener("message", listener);
  });
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);

  if (options.body) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${getApiUrl()}${path}`, {
    ...options,
    credentials: "include",
    cache: "no-store",
    signal: options.signal ?? AbortSignal.timeout(15000),
    headers,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));

    throw new ApiError(
      typeof error.detail === "string"
        ? error.detail
        : "Request failed",
      response.status,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const makeOptions = () => ({
    ...options,
    headers: { ...(options.headers ?? {}), Authorization: `Bearer ${accessToken}` },
  });
  try {
    return await request<T>(path, makeOptions());
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      accessToken = null;
      await refresh();
      return request<T>(path, makeOptions());
    }
    throw error;
  }
}
export async function publicApiRequest<T>(path: string, options: RequestInit = {}): Promise<T> { return request<T>(path, options); }

export async function login(
  email: string,
  password: string,
): Promise<AuthUser> {
  accessToken = null;

  const result = await request<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

  accessToken = result.access_token;

  return getCurrentUser();
}

export async function register(
  data: Record<string, unknown>,
) {
  return request("/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function refresh(): Promise<void> {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    try {
      await refreshAcrossTabs();
    } catch (error) {
      accessToken = null;
      throw error;
    }
  })();

  try {
    await refreshPromise;
  } finally {
    refreshPromise = null;
  }
}

async function fetchCurrentUser(): Promise<AuthUser> {
  return request<AuthUser>("/auth/me", {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });
}

export async function getCurrentUser(): Promise<AuthUser> {
  if (!accessToken) {
    await refresh();
  }

  try {
    return await fetchCurrentUser();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      accessToken = null;

      await refresh();

      return fetchCurrentUser();
    }

    throw error;
  }
}

export async function logout(): Promise<void> {
  if (refreshPromise) {
    await refreshPromise.catch(() => {});
  }

  await request("/auth/logout", {
    method: "POST",
  });

  accessToken = null;
}
