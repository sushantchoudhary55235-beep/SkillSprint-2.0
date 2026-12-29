import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiService, ApiTimeoutError } from './api';

describe('ApiService request cancellation', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('preserves auth headers and completes normal requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: 'ok' }),
    });
    vi.stubGlobal('fetch', fetchMock);
    const service = new ApiService('/api', 1000);
    service.setToken('test-token');

    await expect(service.request('/health')).resolves.toEqual({ status: 'ok' });
    const request = fetchMock.mock.calls[0][1] as RequestInit;
    expect((request.headers as Record<string, string>).Authorization).toBe('Bearer test-token');
    expect(request.signal).toBeInstanceOf(AbortSignal);
  });

  it('aborts timed-out requests with a distinguishable timeout error', async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, init?: RequestInit) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener('abort', () => {
          reject(new DOMException('aborted', 'AbortError'));
        });
      })
    );
    vi.stubGlobal('fetch', fetchMock);
    const service = new ApiService('/api', 10);

    await expect(service.request('/slow')).rejects.toBeInstanceOf(ApiTimeoutError);
  });

  it('propagates caller cancellation without turning it into a timeout', async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, init?: RequestInit) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener('abort', () => {
          reject(new DOMException('aborted', 'AbortError'));
        });
      })
    );
    vi.stubGlobal('fetch', fetchMock);
    const service = new ApiService('/api', 1000);
    const caller = new AbortController();

    const request = service.request('/cancel', { signal: caller.signal });
    caller.abort();

    await expect(request).rejects.toMatchObject({ name: 'AbortError' });
  });
});

describe('ApiService admin operations', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('loads platform overview, institution analytics, and filtered users from existing admin routes', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);
    const service = new ApiService('/api/v1', 1000);

    await service.getAdminOverview();
    await service.getAdminInstitutionAnalytics(2, 10);
    await service.listAdminUsers({ role: 'teacher', status: 'pending', skip: 20, limit: 20 });

    expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual([
      '/api/v1/admin/overview',
      '/api/v1/admin/analytics/institutions?page=2&page_size=10',
      '/api/v1/users/?role=teacher&status=pending&skip=20&limit=20',
    ]);
  });

  it('submits required rejection data to the existing user and question moderation routes', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', fetchMock);
    const service = new ApiService('/api/v1', 1000);

    await service.rejectAdminTeacher('teacher/123', 'Incomplete credentials');
    await service.rejectAdminQuestion('question/456', 'Needs clearer answer options');

    expect(String(fetchMock.mock.calls[0][0])).toBe('/api/v1/users/teacher%2F123/reject-teacher?reason=Incomplete+credentials');
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: 'POST' });
    expect(String(fetchMock.mock.calls[1][0])).toBe('/api/v1/questions/question%2F456/reject');
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toEqual({
      action: 'reject',
      reason: 'Needs clearer answer options',
    });
  });
});
