import { parseRange } from './flowdata.js';

const KEY = 'wind-tunnel:prefs:v1';
const LAYERS = ['lines', 'arrows', 'ghost', 'nearside', 'readout', 'legend'];
const NUMBERS = ['speedKmh', 'density', 'lineOpacity', 'arrowSpeed'];

function clean(raw, { cars, wings, views, looks }) {
  if (!raw || typeof raw !== 'object') return {};
  const out = {};
  for (const [field, options] of [['car', cars], ['wing', wings], ['view', views], ['look', looks]]) {
    if (options.includes(raw[field])) out[field] = raw[field];
  }
  for (const field of NUMBERS) {
    if (Number.isFinite(raw[field])) out[field] = raw[field];
  }
  const range = Array.isArray(raw.range) ? parseRange(raw.range[0], raw.range[1]) : null;
  if (range) out.range = range;
  if (raw.layers && typeof raw.layers === 'object') {
    const layers = LAYERS.filter((k) => typeof raw.layers[k] === 'boolean').map((k) => [k, raw.layers[k]]);
    if (layers.length) out.layers = Object.fromEntries(layers);
  }
  return out;
}

export function readPrefs(storage, choices, log = console) {
  try {
    const raw = storage.getItem(KEY);
    return raw ? clean(JSON.parse(raw), choices) : {};
  } catch (err) {
    log.warn('Saved settings could not be read; using the defaults.', err);
    return {};
  }
}

export function savePrefs(storage, prefs, log = console) {
  try {
    storage.setItem(KEY, JSON.stringify(prefs));
  } catch (err) {
    log.warn('Settings could not be saved.', err);
  }
}
