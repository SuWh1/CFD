const STEP = 0.05;
const RAMP = 0.8;
const LINE_ALPHA = 0.92;
const SIDE_Y = 0.25;
const SLOWEST = 0.05;
const FIELDS = ['points', 'speed', 'time', 'alpha', 'left', 'presence'];

export function unitHash(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967296;
}

export function ramp(dist) {
  return Math.pow(Math.min(Math.max(dist, 0) / RAMP, 1), 1.5);
}

function fadeAt(dist, left, x, tail) {
  const die = Math.min(Math.max((tail - x) / 2, 0), 1);
  return ramp(dist) * ramp(left) * die;
}

function resampleLine(flow, start, count, step, tail) {
  const { points, speed } = flow;
  const key = `${points[start * 3 + 1]},${points[start * 3 + 2]}`;
  const glow = 0.75 + 0.25 * unitHash(`${key}:glow`);
  const line = { key, points: [], speed: [], time: [], alpha: [], left: [] };
  let length = 0;
  for (let i = start; i < start + count - 1; i++) {
    const a = i * 3;
    length += Math.hypot(points[a + 3] - points[a], points[a + 4] - points[a + 1], points[a + 5] - points[a + 2]);
  }
  let travelled = 0;
  let n = 0;
  for (let i = start; i < start + count - 1; i++) {
    const a = i * 3;
    const seg = Math.hypot(points[a + 3] - points[a], points[a + 4] - points[a + 1], points[a + 5] - points[a + 2]);
    for (; n * step <= travelled + seg + 1e-6; n++) {
      const k = seg > 0 ? Math.min((n * step - travelled) / seg, 1) : 0;
      const p = [0, 1, 2].map((j) => points[a + j] + (points[a + 3 + j] - points[a + j]) * k);
      const v = speed[i] + (speed[i + 1] - speed[i]) * k;
      const prev = line.speed.length ? line.speed[line.speed.length - 1] : v;
      line.time.push(n ? line.time[n - 1] + step / Math.max(0.5 * (v + prev), SLOWEST) : 0);
      line.points.push(...p);
      line.speed.push(v);
      line.left.push(Math.max(length - n * step, 0));
      line.alpha.push(glow * fadeAt(n * step, line.left[n], p[0], tail) * LINE_ALPHA);
    }
    travelled += seg;
  }
  const meanY = line.points.reduce((sum, v, i) => (i % 3 === 1 ? sum + v : sum), 0) / line.speed.length;
  return { ...line, side: meanY < -SIDE_Y ? -1 : meanY > SIDE_Y ? 1 : 0 };
}

function emptyShape(keys, counts, side) {
  const starts = new Int32Array(counts.length);
  for (let k = 1; k < counts.length; k++) starts[k] = starts[k - 1] + counts[k - 1];
  const total = counts.reduce((sum, c) => sum + c, 0);
  return {
    keys,
    rank: Float32Array.from(keys, (key) => unitHash(key)),
    side: Int8Array.from(side),
    starts,
    counts: Int32Array.from(counts),
    points: new Float32Array(total * 3),
    speed: new Float32Array(total),
    time: new Float32Array(total),
    alpha: new Float32Array(total),
    left: new Float32Array(total),
    presence: new Float32Array(counts.length),
  };
}

export function flowShape(flow, tail, step = STEP) {
  const lines = [];
  let start = 0;
  for (const count of flow.header.counts) {
    if (count > 1) lines.push(resampleLine(flow, start, count, step, tail));
    start += count;
  }
  const shape = emptyShape(lines.map((l) => l.key), lines.map((l) => l.speed.length), lines.map((l) => l.side));
  lines.forEach((line, k) => {
    const s = shape.starts[k];
    shape.points.set(line.points, s * 3);
    shape.speed.set(line.speed, s);
    shape.time.set(line.time, s);
    shape.alpha.set(line.alpha, s);
    shape.left.set(line.left, s);
    shape.presence[k] = 1;
  });
  return shape;
}

function copyLine(target, u, src, k, present) {
  const last = src.counts[k] - 1;
  for (let s = 0; s < target.counts[u]; s++) {
    const i = target.starts[u] + s;
    const j = src.starts[k] + Math.min(s, last);
    target.points.set(src.points.subarray(j * 3, j * 3 + 3), i * 3);
    target.speed[i] = src.speed[j];
    target.time[i] = src.time[j];
    target.alpha[i] = present && s <= last ? src.alpha[j] : 0;
    target.left[i] = s <= last ? src.left[j] : 0;
  }
  target.presence[u] = present ? src.presence[k] : 0;
}

export function blendShapes(from, to) {
  const fromIndex = new Map(from.keys.map((key, i) => [key, i]));
  const toKeys = new Set(to.keys);
  const pairs = [
    ...to.keys.map((key, j) => [fromIndex.get(key) ?? -1, j]),
    ...from.keys.flatMap((key, i) => (toKeys.has(key) || from.presence[i] === 0 ? [] : [[i, -1]])),
  ];
  const keys = pairs.map(([i, j]) => (j < 0 ? from.keys[i] : to.keys[j]));
  const counts = pairs.map(([i, j]) => Math.max(i < 0 ? 0 : from.counts[i], j < 0 ? 0 : to.counts[j]));
  const side = pairs.map(([i, j]) => (j < 0 ? from.side[i] : to.side[j]));
  const a = emptyShape(keys, counts, side);
  const b = emptyShape(keys, counts, side);
  pairs.forEach(([i, j], u) => {
    copyLine(a, u, i < 0 ? to : from, i < 0 ? j : i, i >= 0);
    copyLine(b, u, j < 0 ? from : to, j < 0 ? i : j, j >= 0);
  });
  return { a, b };
}

export function sampleBlend({ a, b }, t, out = { ...a, ...Object.fromEntries(FIELDS.map((f) => [f, a[f].slice()])) }) {
  for (const f of FIELDS) {
    const [from, to, live] = [a[f], b[f], out[f]];
    for (let i = 0; i < live.length; i++) live[i] = from[i] + (to[i] - from[i]) * t;
  }
  return out;
}

export function pointAt({ points, time }, start, count, t, out) {
  let lo = start;
  let hi = start + count - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (time[mid] <= t) lo = mid; else hi = mid;
  }
  const k = Math.min(Math.max((t - time[lo]) / Math.max(time[hi] - time[lo], 1e-6), 0), 1);
  for (let j = 0; j < 3; j++) out[j] = points[lo * 3 + j] + (points[hi * 3 + j] - points[lo * 3 + j]) * k;
  return lo;
}
