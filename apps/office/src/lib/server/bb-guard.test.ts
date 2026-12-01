import assert from 'node:assert/strict';
import { test } from 'node:test';
import { refuseCrossSiteRead } from './bb-guard.ts';

const read = (headers: Record<string, string>) =>
  refuseCrossSiteRead(
    new Request('http://127.0.0.1:4500/api/targets', {
      headers: { host: '127.0.0.1:4500', ...headers }
    })
  );

test('the office page, the address bar and a script with no browser headers may read', () => {
  assert.equal(read({ 'sec-fetch-site': 'same-origin' }), null);
  assert.equal(read({ 'sec-fetch-site': 'none' }), null);
  assert.equal(read({}), null);
  assert.equal(read({ origin: 'http://127.0.0.1:4500' }), null);
});

test('another page in the browser may not, even on this computer', () => {
  assert.equal(read({ 'sec-fetch-site': 'cross-site' })?.status, 403);
  assert.equal(read({ 'sec-fetch-site': 'same-site' })?.status, 403);
  assert.equal(read({ origin: 'http://localhost:3000' })?.status, 403);
  assert.equal(read({ origin: 'null' })?.status, 403);
});
