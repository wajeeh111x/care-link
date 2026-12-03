import { describe, it, expect, vi } from 'vitest';
import { checkHealth } from '../src/lib/api';
describe('health client', () => {
 it('connects and uses configured URL', async () => { const request = vi.fn().mockResolvedValue(new Response('{"status":"ok"}')); expect(await checkHealth('http://localhost:8000/', request)).toBe(true); expect(request.mock.calls[0]?.[0]).toBe('http://localhost:8000/api/v1/health'); });
 it.each([new Response('{}'), new Response('invalid'), new Response('', {status:503})])('rejects invalid responses', async response => { expect(await checkHealth('http://localhost', vi.fn().mockResolvedValue(response))).toBe(false); });
 it('handles unavailable backend', async () => { expect(await checkHealth('http://localhost', vi.fn().mockRejectedValue(new Error('offline')))).toBe(false); });
});
