import assert from 'node:assert/strict';
import { test } from 'node:test';
import { isRound, pieces, symmetryAxle, wheelAxis } from '../../app/static/axle.js';
import { FULL_TURN } from '../../app/static/wheels.js';

const rimMesh = ({ tiltX = 0, tiltZ = 0, dx = 0, dz = 0 } = {}) => {
  const at = (r, a, h) => [r * Math.cos(a), h, r * Math.sin(a)];
  const quad = (p, q, r, s) => [...p, ...q, ...r, ...p, ...r, ...s];
  const tris = [];
  const segs = 40;
  const profile = [[-0.16, 0.27], [-0.14, 0.25], [-0.05, 0.24], [0.05, 0.24], [0.14, 0.25], [0.16, 0.27]];
  for (let k = 0; k < segs; k += 1) {
    const [a, b] = [(k / segs) * FULL_TURN, ((k + 1) / segs) * FULL_TURN];
    profile.slice(1).forEach(([h, r], i) => {
      const [h0, r0] = profile[i];
      tris.push(...quad(at(r0, a, h0), at(r0, b, h0), at(r, b, h), at(r, a, h)));
    });
    tris.push(...quad(at(0.05, a, 0.12), at(0.05, b, 0.12), at(0.1, b, 0.12), at(0.1, a, 0.12)));
  }
  for (let s = 0; s < 7; s += 1) {
    const a = (s / 7) * FULL_TURN;
    tris.push(...quad(at(0.1, a, 0.12), at(0.1, a + 0.12, 0.12), at(0.24, a + 0.3, 0.05), at(0.24, a + 0.18, 0.05)));
  }
  tris.push(...at(0.3, 0.2, 0.2), ...at(0.31, 0.2, 0.2), ...at(0.3, 0.21, 0.21));
  const [cx, sx, cz, sz] = [Math.cos(tiltX), Math.sin(tiltX), Math.cos(tiltZ), Math.sin(tiltZ)];
  const out = [];
  for (let i = 0; i < tris.length; i += 3) {
    const [x, y, z] = tris.slice(i, i + 3);
    const [y1, z1] = [y * cx - z * sx, y * sx + z * cx];
    out.push(x * cz - y1 * sz + dx, x * sz + y1 * cz, z1 + dz);
  }
  return out;
};
const degBetween = (a, b) => (Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))) * 180) / Math.PI;

test('should find the true axle of a rim that the model tilts and shifts off the hub', () => {
  const tiltX = (0.8 * Math.PI) / 180;
  const tiltZ = (-0.3 * Math.PI) / 180;
  const { axis, centre } = wheelAxis(rimMesh({ tiltX, tiltZ, dx: 0.002, dz: -0.003 }));
  const truth = [-Math.sin(tiltZ) * Math.cos(tiltX), Math.cos(tiltZ) * Math.cos(tiltX), Math.sin(tiltX)];
  assert.ok(degBetween(axis, truth) < 0.05, `axis off by ${degBetween(axis, truth)} deg`);
  assert.ok(Math.hypot(centre[0] - 0.002, centre[2] + 0.003) < 0.0003, `centre ${centre}`);
});

test('should leave a straight, centred rim on the hub axis', () => {
  const { axis, centre } = wheelAxis(rimMesh());
  assert.ok(degBetween(axis, [0, 1, 0]) < 0.01);
  assert.ok(Math.hypot(centre[0], centre[2]) < 0.0001);
});

test('should split a mesh into pieces that share no corner', () => {
  const keys = ['a', 'b', 'c', 'c', 'b', 'd', 'x', 'y', 'z'];
  assert.deepEqual(pieces(keys).map((p) => [...p].sort()), [[0, 1], [2]]);
});

test('should call a ring round and a lone bolt not round', () => {
  const ring = rimMesh();
  const bolt = [0.05, 0.1, 0, 0.06, 0.1, 0, 0.05, 0.1, 0.01];
  assert.equal(isRound(ring), true);
  assert.equal(isRound(bolt), false);
});

const spokedFace = ({ tiltX = 0, dz = 0 } = {}) => {
  const raw = [];
  for (let s = 0; s < 7; s += 1) {
    for (let k = 0; k < 6; k += 1) {
      const a0 = (s / 7) * FULL_TURN + (k / 6) * (FULL_TURN / 7);
      [0.06, 0.12, 0.25].forEach((r) => raw.push([r * Math.cos(a0), 0, r * Math.sin(a0)]));
    }
    for (let r = 0.07; r < 0.24; r += 0.01) {
      const a = (s / 7) * FULL_TURN + 0.4 * r;
      raw.push([r * Math.cos(a), -0.03 * r, r * Math.sin(a)], [r * Math.cos(a + 0.08), -0.03 * r, r * Math.sin(a + 0.08)]);
    }
  }
  const [c, s] = [Math.cos(tiltX), Math.sin(tiltX)];
  return raw.flatMap(([x, y, z]) => [x, y * c - z * s, y * s + z * c + dz]);
};

test('should find the axle a spoked face repeats around, even when it starts tilted and off centre', () => {
  const tilt = (1.5 * Math.PI) / 180;
  const fit = symmetryAxle(spokedFace({ tiltX: tilt, dz: 0.003 }), { axis: [0, 1, 0], centre: [0, 0, 0] });
  assert.equal(fit.order, 7);
  assert.ok(degBetween(fit.axis, [0, Math.cos(tilt), Math.sin(tilt)]) < 0.1, `axis off by ${degBetween(fit.axis, [0, Math.cos(tilt), Math.sin(tilt)])} deg`);
  assert.ok(Math.abs(fit.centre[2] - 0.003) < 0.0005 && Math.abs(fit.centre[0]) < 0.0005, `centre ${fit.centre}`);
  assert.ok(fit.miss < 0.0005);
});

test('should report a large miss for a piece that has no spoke symmetry', () => {
  const lump = [0.1, 0, 0, 0.12, 0, 0.01, 0.2, 0, -0.05, 0.05, 0, 0.2, -0.15, 0, 0.02];
  assert.ok(symmetryAxle(lump, { axis: [0, 1, 0], centre: [0, 0, 0] }).miss > 0.001);
});
