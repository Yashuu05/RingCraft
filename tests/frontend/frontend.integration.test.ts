import test from 'node:test';
import assert from 'node:assert/strict';

import {
  dedupedFetch,
  getCached,
  invalidateCache,
  setCached,
} from '../../src/api/cache.ts';
import {
  CLOUD_API_BASE_URL,
  LOCAL_API_BASE_URL,
  RingCraftRequestError,
  apiRequest,
} from '../../src/api/client.ts';
import {
  hero,
  journey,
  navDropdowns,
  problem,
  searchEntries,
  solution,
} from '../../src/data/content.ts';

test('Landing page content contracts: 3 problem items, 5 solution stages, 6 journey steps', () => {
  assert.equal(problem.items.length, 3);
  assert.equal(solution.stages.length, 5);
  assert.equal(journey.steps.length, 6);
  assert.ok(hero.titleLines.length >= 2);
  assert.ok(navDropdowns.product.items.length >= 3);
  assert.ok(navDropdowns.features.items.length >= 3);
  assert.ok(searchEntries.length >= 5);
});

test('API cache deduplicates inflight calls and invalidates by prefix', async () => {
  invalidateCache();
  let calls = 0;
  const fetcher = async () => {
    calls += 1;
    await new Promise((r) => setTimeout(r, 10));
    return { ok: true, count: calls };
  };

  const [a, b] = await Promise.all([
    dedupedFetch('cloud:workflows:10', fetcher, 5000),
    dedupedFetch('cloud:workflows:10', fetcher, 5000),
  ]);

  assert.equal(calls, 1);
  assert.deepEqual(a, b);
  assert.deepEqual(getCached('cloud:workflows:10'), { ok: true, count: 1 });

  setCached('other:key', 42, 5000);
  invalidateCache('cloud:');
  assert.equal(getCached('cloud:workflows:10'), null);
  assert.equal(getCached('other:key'), 42);
});

test('apiRequest attaches auth headers and normalizes RingCraftRequestError', async () => {
  assert.equal(CLOUD_API_BASE_URL, 'http://127.0.0.1:8000/api/v1');
  assert.equal(LOCAL_API_BASE_URL, 'http://127.0.0.1:8000/api/v1');

  const originalFetch = globalThis.fetch;
  try {
    let capturedHeaders: Record<string, string> = {};
    globalThis.fetch = (async (_url: string, init?: RequestInit) => {
      capturedHeaders = (init?.headers ?? {}) as Record<string, string>;
      return new Response(
        JSON.stringify({
          error: {
            code: 'UNAUTHORIZED',
            message: 'Local API authentication token is required.',
            request_id: 'req-123',
          },
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      );
    }) as typeof fetch;

    await assert.rejects(
      () =>
        apiRequest('/sandbox/generate', {
          method: 'POST',
          localToken: 'tok-abc',
          bearerToken: 'fb-jwt',
          body: { scenario: 'normal' },
        }),
      (err: unknown) => {
        assert.ok(err instanceof RingCraftRequestError);
        assert.equal(err.code, 'UNAUTHORIZED');
        assert.equal(err.status, 401);
        assert.equal(err.requestId, 'req-123');
        return true;
      },
    );

    assert.equal(capturedHeaders['X-RingCraft-Token'], 'tok-abc');
    assert.equal(capturedHeaders.Authorization, 'Bearer fb-jwt');
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('apiRequest throws NETWORK_UNREACHABLE on transport failure', async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = (async () => {
      throw new TypeError('Failed to fetch');
    }) as typeof fetch;

    await assert.rejects(
      () => apiRequest('/health'),
      (err: unknown) => {
        assert.ok(err instanceof RingCraftRequestError);
        assert.equal(err.code, 'NETWORK_UNREACHABLE');
        assert.equal(err.status, 0);
        return true;
      },
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

import { mapFirebaseError } from '../../src/lib/firebase.ts';

test('mapFirebaseError handles OAuth, verification, and credential errors cleanly', () => {
  assert.match(mapFirebaseError({ code: 'auth/wrong-password' }), /Incorrect email or password/);
  assert.match(mapFirebaseError({ code: 'auth/popup-closed-by-user' }), /cancelled/);
  assert.match(mapFirebaseError({ code: 'auth/popup-blocked' }), /blocked/);
  assert.match(mapFirebaseError({ code: 'auth/expired-action-code' }), /expired/);
  assert.match(mapFirebaseError({ code: 'auth/invalid-action-code' }), /invalid/);
});
