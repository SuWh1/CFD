import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readPrefs, savePrefs } from '../../app/static/prefs.js';

const CHOICES = { cars: ['porsche', 'w17'], wings: ['gt3rs', 'high', 'low'], views: ['hero', 'side'], looks: ['original', 'studio'] };

function memoryStorage(initial = {}) {
  const data = new Map(Object.entries(initial));
  return { getItem: (k) => (data.has(k) ? data.get(k) : null), setItem: (k, v) => data.set(k, String(v)), data };
}

const quiet = { warn: () => {} };

const SAVED = {
  car: 'w17', wing: 'high', speedKmh: 250, view: 'side', look: 'studio',
  density: 0.8, lineOpacity: 0.6, arrowSpeed: 1.5, range: [30, 90],
  layers: { lines: true, arrows: false, ghost: true, nearside: false, readout: true, legend: false },
};

test('should give back the settings that were saved', () => {
  const storage = memoryStorage();
  savePrefs(storage, SAVED, quiet);
  assert.deepEqual(readPrefs(storage, CHOICES, quiet), SAVED);
});

test('should drop saved values that are no longer valid', () => {
  const storage = memoryStorage();
  savePrefs(storage, {
    car: 'ferrari', wing: 'none', view: 'drone', look: 'neon', speedKmh: 'fast', density: null, lineOpacity: 0.5,
    arrowSpeed: Infinity, range: [90, 30], layers: { lines: 'yes', arrows: false, extra: true },
  }, quiet);
  assert.deepEqual(readPrefs(storage, CHOICES, quiet), { lineOpacity: 0.5, layers: { arrows: false } });
});

test('should start from the defaults when the saved data is broken', () => {
  const warnings = [];
  const storage = memoryStorage({ 'wind-tunnel:prefs:v1': '{not json' });
  assert.deepEqual(readPrefs(storage, CHOICES, { warn: (...a) => warnings.push(a) }), {});
  assert.equal(warnings.length, 1);
});

test('should keep working when the browser blocks storage', () => {
  const blocked = { getItem: () => { throw new Error('denied'); }, setItem: () => { throw new Error('denied'); } };
  assert.deepEqual(readPrefs(blocked, CHOICES, quiet), {});
  assert.doesNotThrow(() => savePrefs(blocked, SAVED, quiet));
});
