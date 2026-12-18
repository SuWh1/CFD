import { FULL_TURN } from './wheels.js';

const AXIS_PASSES = 8;
const ROUND_SECTORS = 16; // a piece reaching all round its axle but one sector is a ring, not a bolt or valve
const SPOKE_ORDERS = [3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
const SYMMETRY_CELLS = [0.01, 0.003]; // m: coarse search first, then fine
const SYMMETRY_SAMPLES = 300;
const LIKELY_ORDERS = 2; // the two strongest repeats, plus their divisors: twin spokes repeat at both pair and spoke count
const SYMMETRY_DONE = 0.0003; // m: a piece already landing this close on itself needs no search

export function pieces(keys) {
  const ids = new Map();
  const parent = [];
  const root = (a) => {
    let r = a;
    while (parent[r] !== r) r = parent[r];
    for (let n = a; parent[n] !== r; n = parent[n]) parent[n] = r;
    return r;
  };
  const id = (key) => {
    if (!ids.has(key)) {
      ids.set(key, parent.length);
      parent.push(parent.length);
    }
    return ids.get(key);
  };
  const corners = [];
  for (let t = 0; t + 2 < keys.length; t += 3) {
    const [a, b, c] = [id(keys[t]), id(keys[t + 1]), id(keys[t + 2])];
    parent[root(b)] = root(a);
    parent[root(c)] = root(a);
    corners.push(a);
  }
  const groups = new Map();
  corners.forEach((a, t) => {
    const r = root(a);
    if (!groups.has(r)) groups.set(r, []);
    groups.get(r).push(t);
  });
  return [...groups.values()];
}

export function isRound(triangles) {
  const sectors = new Set();
  for (let t = 0; t + 8 < triangles.length; t += 9) {
    const x = triangles[t] + triangles[t + 3] + triangles[t + 6];
    const z = triangles[t + 2] + triangles[t + 5] + triangles[t + 8];
    sectors.add(Math.floor(((Math.atan2(z, x) + Math.PI) / FULL_TURN) * ROUND_SECTORS) % ROUND_SECTORS);
  }
  return sectors.size >= ROUND_SECTORS - 1;
}

export function wheelAxis(triangles) {
  const c = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  const mid = [0, 0, 0];
  let area = 0;
  for (let t = 0; t + 8 < triangles.length; t += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = triangles.slice(t, t + 9);
    const n = [(by - ay) * (cz - az) - (bz - az) * (cy - ay), (bz - az) * (cx - ax) - (bx - ax) * (cz - az), (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)];
    const twice = Math.hypot(...n);
    if (twice === 0) continue;
    n.forEach((ni, i) => n.forEach((nj, j) => { c[i][j] += (ni * nj) / twice; }));
    [ax + bx + cx, ay + by + cy, az + bz + cz].forEach((s, i) => { mid[i] += (s / 3) * twice; });
    area += twice;
  }
  if (!area) return { axis: [0, 1, 0], centre: [0, 0, 0] };
  let axis = [0, 1, 0];
  for (let k = 0; k < AXIS_PASSES; k += 1) {
    const along = c.map((row) => row[0] * axis[0] + row[1] * axis[1] + row[2] * axis[2]);
    const across = (c[0][0] + c[1][1] + c[2][2] - (along[0] * axis[0] + along[1] * axis[1] + along[2] * axis[2])) / 2;
    const next = along.map((a, i) => a - across * axis[i]);
    const length = Math.hypot(...next) * Math.sign(next[1] || 1);
    if (!length) break;
    axis = next.map((a) => a / length);
  }
  const centre = mid.map((m) => m / area);
  const shift = centre[0] * axis[0] + centre[1] * axis[1] + centre[2] * axis[2];
  return { axis, centre: centre.map((m, i) => m - shift * axis[i]) };
}

const unit = (v) => v.map((c) => c / Math.hypot(...v));
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

const CELLS = 4096; // per axis: wheels span under a metre, so cell indices never wrap

function nearness(points, cell) {
  const key = (cx, cy, cz) => ((cx + CELLS / 2) * CELLS + cy + CELLS / 2) * CELLS + cz + CELLS / 2;
  const grid = new Map();
  for (let i = 0; i < points.length; i += 3) {
    const k = key(Math.floor(points[i] / cell), Math.floor(points[i + 1] / cell), Math.floor(points[i + 2] / cell));
    if (!grid.has(k)) grid.set(k, []);
    grid.get(k).push(i);
  }
  return ([x, y, z]) => {
    let best = cell * cell;
    const [cx, cy, cz] = [Math.floor(x / cell), Math.floor(y / cell), Math.floor(z / cell)];
    for (let a = -1; a <= 1; a += 1) {
      for (let b = -1; b <= 1; b += 1) {
        for (let c = -1; c <= 1; c += 1) {
          const near = grid.get(key(cx + a, cy + b, cz + c));
          if (near) {
            for (const i of near) {
              const d = (points[i] - x) ** 2 + (points[i + 1] - y) ** 2 + (points[i + 2] - z) ** 2;
              if (d < best) best = d;
            }
          }
        }
      }
    }
    return Math.sqrt(best);
  };
}

function turned(p, { axis, centre }, angle) {
  const d = p.map((c, i) => c - centre[i]);
  const across = cross(axis, d);
  const along = dot(axis, d) * (1 - Math.cos(angle));
  return d.map((c, i) => c * Math.cos(angle) + across[i] * Math.sin(angle) + axis[i] * along + centre[i]);
}

function likelyOrders(sample, { centre }, e1, e2) {
  const angles = sample.map((p) => {
    const d = p.map((c, i) => c - centre[i]);
    return Math.atan2(dot(d, e2), dot(d, e1));
  });
  const strength = (k) => Math.hypot(angles.reduce((s, a) => s + Math.cos(k * a), 0), angles.reduce((s, a) => s + Math.sin(k * a), 0));
  const top = [...SPOKE_ORDERS].sort((a, b) => strength(b) - strength(a)).slice(0, LIKELY_ORDERS);
  return SPOKE_ORDERS.filter((k) => top.some((t) => t % k === 0));
}

export function symmetryAxle(points, start) {
  const e1 = unit(cross(start.axis, [0, 0, 1]));
  const e2 = cross(e1, start.axis);
  const frame = ([ta, tb, u, v]) => ({
    axis: unit(start.axis.map((c, i) => c + ta * e1[i] + tb * e2[i])),
    centre: start.centre.map((c, i) => c + u * e1[i] + v * e2[i]),
  });
  const every = Math.max(1, Math.floor(points.length / 3 / SYMMETRY_SAMPLES));
  const sample = [];
  for (let i = 0; i < points.length; i += 3 * every) sample.push(points.slice(i, i + 3));
  const cost = (near, order, x) => {
    const f = frame(x);
    return sample.reduce((s, p) => s + near(turned(p, f, FULL_TURN / order)), 0) / sample.length;
  };
  const [coarse, fine] = SYMMETRY_CELLS.map((cell) => nearness(points, cell));
  const exact = SPOKE_ORDERS.map((order) => ({ order, miss: cost(fine, order, [0, 0, 0, 0]) })).reduce((a, b) => (b.miss < a.miss ? b : a));
  if (exact.miss < SYMMETRY_DONE) return { ...start, ...exact };
  const descend = (near, order, from, first) => {
    let [x, steps, now] = [from, first, cost(near, order, from)];
    while (steps[0] > first[0] / 32) {
      let moved = false;
      for (let k = 0; k < 4; k += 1) {
        for (const sign of [1, -1]) {
          const y = x.map((c, i) => (i === k ? c + sign * steps[k] : c));
          const c = cost(near, order, y);
          if (c < now) [x, now, moved] = [y, c, true];
        }
      }
      if (!moved) steps = steps.map((s) => s / 2);
    }
    return { x, now };
  };
  const rough = likelyOrders(sample, start, e1, e2)
    .map((order) => ({ order, ...descend(coarse, order, [0, 0, 0, 0], [0.02, 0.02, 0.004, 0.004]) }))
    .reduce((a, b) => (b.now < a.now ? b : a));
  const { order } = rough;
  const { x } = descend(fine, order, rough.x, [0.004, 0.004, 0.001, 0.001]);
  const { axis, centre } = frame(x);
  const shift = dot(centre, axis);
  return { axis, centre: centre.map((c, i) => c - shift * axis[i]), order, miss: cost(fine, order, x) };
}
