import assert from 'node:assert/strict';
import { test } from 'node:test';
import { colourTable, forceReadout, parseFlow, parseRange, velocityColour } from '../../app/static/flowdata.js';

function packed(counts, points, speed) {
  let header = new TextEncoder().encode(JSON.stringify({ counts, lift_area: 0.5 }));
  const pad = (4 - (header.length % 4)) % 4;
  header = new Uint8Array([...header, ...Array(pad).fill(32)]);
  const buf = new ArrayBuffer(4 + header.length + points.length * 4 + speed.length * 4);
  new DataView(buf).setUint32(0, header.length, true);
  new Uint8Array(buf, 4).set(header);
  new Float32Array(buf, 4 + header.length, points.length).set(points);
  new Float32Array(buf, 4 + header.length + points.length * 4, speed.length).set(speed);
  return buf;
}

const META = { velocity: [20, 100], stops: [[0, [0, 0, 1]], [0.5, [0, 1, 0]], [1, [1, 0, 0]]] };

test('should read counts, points and speed from the packed flow', () => {
  const flow = parseFlow(packed([2, 1], [0, 1, 2, 3, 4, 5, 6, 7, 8], [1.0, 1.1, 1.2]));
  assert.deepEqual(flow.header.counts, [2, 1]);
  assert.equal(flow.header.lift_area, 0.5);
  assert.deepEqual([...flow.points], [0, 1, 2, 3, 4, 5, 6, 7, 8]);
  assert.deepEqual([...flow.speed].map((s) => s.toFixed(2)), ['1.00', '1.10', '1.20']);
});

test('should colour air below the scale with the first stop and above it with the last', () => {
  assert.deepEqual(velocityColour(META, 5), [0, 0, 1]);
  assert.deepEqual(velocityColour(META, 140), [1, 0, 0]);
});

test('should blend between stops in metres per second', () => {
  const mid = velocityColour(META, 40);
  assert.deepEqual(mid.map((c) => Number(c.toFixed(3))), [0, 0.5, 0.5]);
});

test('should give the ramp colours from the lookup table', () => {
  const { table, offset } = colourTable(META, 5);
  assert.deepEqual([...table.slice(offset(40), offset(40) + 3)].map((c) => Number(c.toFixed(3))), [0, 0.5, 0.5]);
});

test('should clamp lookups outside the velocity scale to its ends', () => {
  const { table, offset } = colourTable(META, 5);
  assert.deepEqual([...table.slice(offset(5), offset(5) + 3)], [0, 0, 1]);
  assert.deepEqual([...table.slice(offset(140), offset(140) + 3)], [1, 0, 0]);
});

test('should accept a colour range only when it is a real increasing range', () => {
  assert.deepEqual(parseRange('20', '100'), [20, 100]);
  assert.equal(parseRange('80', '40'), null);
  assert.equal(parseRange('', '100'), null);
  assert.equal(parseRange('-5', '100'), null);
  assert.equal(parseRange('20', '900'), null);
});

test('should report whole-car downforce and drag for a CFD flow', () => {
  const r = forceReadout({ source: 'cfd', lift: 0.5, drag: 0.25 }, 40);
  assert.ok(Math.abs(r.newtons - 980) < 1e-9);
  assert.equal(r.label, 'Downforce · whole car');
  assert.equal(r.note, 'drag 0.49 kN · CFD');
});

test('should call it lift, not negative downforce, when the CFD car lifts', () => {
  const r = forceReadout({ source: 'cfd', lift: -0.5, drag: 0.25 }, 40);
  assert.ok(Math.abs(r.newtons - 980) < 1e-9);
  assert.equal(r.label, 'Lift · whole car');
});

test('should report the rear-wing estimate when no CFD run exists', () => {
  const r = forceReadout({ source: 'estimate', lift: 0.5, drag: 0 }, 40);
  assert.ok(Math.abs(r.newtons - 980) < 1e-9);
  assert.equal(r.label, 'Rear-wing downforce');
  assert.equal(r.note, 'estimate');
});
