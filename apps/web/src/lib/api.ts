export async function checkHealth(base = import.meta.env.PUBLIC_API_BASE_URL ?? 'http://127.0.0.1:8000', request: typeof fetch = fetch): Promise<boolean> {
  try {
    const response = await request(`${base.replace(/\/$/, '')}/api/v1/health`, { signal: AbortSignal.timeout(5000), cache: 'no-store' });
    if (!response.ok) return false;
    const data: unknown = await response.json();
    return typeof data === 'object' && data !== null && 'status' in data && data.status === 'ok';
  } catch { return false; }
}
