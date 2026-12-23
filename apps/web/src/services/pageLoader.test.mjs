/* eslint-env node, es2020 */
import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';
import { setImmediate } from 'node:timers/promises';
import loadPage from './pageLoader.js';

const missing = async () => { throw new Error('The page file is gone'); };
let reloads;

beforeEach(() => {
  const stored = new Map();
  reloads = 0;
  globalThis.window = {
    sessionStorage: {
      getItem: key => stored.get(key) ?? null,
      setItem: (key, value) => stored.set(key, value),
      removeItem: key => stored.delete(key),
    },
    location: { reload: () => { reloads += 1; } },
  };
});
afterEach(() => { delete globalThis.window; });

const waitsForReload = async promise => {
  const settled = promise.then(() => 'loaded', () => 'failed');
  return await Promise.race([settled, setImmediate('waiting')]) === 'waiting';
};

test('a page that loads is returned without reloading', async () => {
  const page = { default: () => null };
  assert.equal(await loadPage(async () => page), page);
  assert.equal(reloads, 0);
});

test('a missing page file reloads once and then shows the error', async () => {
  assert.equal(await waitsForReload(loadPage(missing)), true);
  assert.equal(reloads, 1);
  await assert.rejects(loadPage(missing), /The page file is gone/);
  assert.equal(reloads, 1);
});

test('a tab can recover from more than one update', async () => {
  await waitsForReload(loadPage(missing));
  await loadPage(async () => ({}));
  assert.equal(await waitsForReload(loadPage(missing)), true);
  assert.equal(reloads, 2);
});
