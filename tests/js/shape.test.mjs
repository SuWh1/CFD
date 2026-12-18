import assert from 'node:assert/strict';
import { test } from 'node:test';
import { blendShapes, flowShape, pointAt, sampleBlend, unitHash } from '../../app/static/shape.js';

const TAIL = 10;

function flowOf(lines) {
  return {
    header: { counts: lines.map((l) => l.points.length) },
    points: Float32Array.from(lines.flatMap((l) => l.points.flat())),
    speed: Float32Array.from(lines.flatMap((l) => l.speed)),
  };
}

function straight(y, length, speed = [1, 1]) {
  return { points: [[-1.2, y, 0.5], [-1.2 + length, y, 0.5]], speed };
}

function close(actual, expected) {
  assert.equal(actual.length, expected.length);
  actual.forEach((v, i) => assert.ok(Math.abs(v - expected[i]) < 1e-5, `${i}: ${v} vs ${expected[i]}`));
}

test('should resample a line at even steps along its length', () => {
  const shape = flowShape(flowOf([straight(0, 2, [1, 2])]), TAIL, 0.5);
  assert.deepEqual([...shape.counts], [5]);
  close([...shape.points].filter((_, i) => i % 3 === 0), [-1.2, -0.7, -0.2, 0.3, 0.8]);
  close([...shape.speed], [1, 1.25, 1.5, 1.75, 2]);
});

test('should add up travel time from the local air speed', () => {
  const shape = flowShape(flowOf([straight(0, 1, [2, 2])]), TAIL, 0.25);
  close([...shape.time], [0, 0.125, 0.25, 0.375, 0.5]);
});

test('should key a line by its seed so it keeps its rank in every flow', () => {
  const a = flowShape(flowOf([straight(0.3, 2)]), TAIL, 0.5);
  const b = flowShape(flowOf([{ points: [[-1.2, 0.3, 0.5], [0, 0.6, 0.9], [1, 0.6, 1.2]], speed: [1, 1, 1] }]), TAIL, 0.5);
  assert.equal(a.keys[0], b.keys[0]);
  assert.equal(a.rank[0], b.rank[0]);
  assert.ok(a.rank[0] >= 0 && a.rank[0] < 1);
});

test('should pair lines by seed and fade the ones only one flow has', () => {
  const from = flowShape(flowOf([straight(0.1, 2), straight(0.2, 2)]), TAIL, 0.5);
  const to = flowShape(flowOf([straight(0.2, 2), straight(0.3, 2)]), TAIL, 0.5);
  const { a, b } = blendShapes(from, to);
  assert.deepEqual(a.keys, [to.keys[0], to.keys[1], from.keys[0]]);
  assert.deepEqual([...a.presence], [1, 0, 1]);
  assert.deepEqual([...b.presence], [1, 1, 0]);
});

test('should start on the old flow and end on the new one', () => {
  const from = flowShape(flowOf([straight(0, 2)]), TAIL, 0.5);
  const to = flowShape(flowOf([{ points: [[-1.2, 0, 0.5], [0.8, 0, 1.5]], speed: [1, 1] }]), TAIL, 0.5);
  const blend = blendShapes(from, to);
  close([...sampleBlend(blend, 0).points], [...from.points]);
  close([...sampleBlend(blend, 1).points], [...to.points]);
  close([...sampleBlend(blend, 0.5).points], [...from.points].map((v, i) => (v + to.points[i]) / 2));
});

test('should hold a shorter line at its end point with no alpha past it', () => {
  const from = flowShape(flowOf([straight(0, 1)]), TAIL, 0.5);
  const to = flowShape(flowOf([straight(0, 2)]), TAIL, 0.5);
  const { a } = blendShapes(from, to);
  assert.deepEqual([...a.counts], [5]);
  close([...a.points.slice(9, 15)], [-0.2, 0, 0.5, -0.2, 0, 0.5]);
  assert.deepEqual([...a.alpha.slice(3)], [0, 0]);
});

test('should drop lines that already faded out when the flow changes again', () => {
  const first = flowShape(flowOf([straight(0.1, 2)]), TAIL, 0.5);
  const second = flowShape(flowOf([straight(0.2, 2)]), TAIL, 0.5);
  const settled = sampleBlend(blendShapes(first, second), 1);
  assert.deepEqual(blendShapes(settled, second).a.keys, second.keys);
});

test('should spread line ranks so a density setting shows a fair subset', () => {
  const ranks = Array.from({ length: 400 }, (_, i) => unitHash(`${i * 0.013},${i * 0.007}`));
  const shown = ranks.filter((r) => r < 0.5).length;
  assert.ok(ranks.every((r) => r >= 0 && r < 1));
  assert.ok(shown > 160 && shown < 240, `${shown} of 400`);
});

test('should place a point along a line by travel time, faster where the air is faster', () => {
  const line = { points: Float32Array.of(9, 9, 9, 0, 0, 0, 1, 0, 0, 3, 0, 0), time: Float32Array.of(0, 0, 1, 2) };
  const out = [0, 0, 0];
  assert.equal(pointAt(line, 1, 3, 1.5, out), 2);
  assert.deepEqual(out, [2, 0, 0]);
  pointAt(line, 1, 3, 0.5, out);
  assert.deepEqual(out, [0.5, 0, 0]);
});

test('should hold a point at the ends of its line instead of running off it', () => {
  const line = { points: Float32Array.of(0, 0, 0, 1, 0, 0, 3, 0, 0), time: Float32Array.of(0, 1, 2) };
  const out = [0, 0, 0];
  pointAt(line, 0, 3, -4, out);
  assert.deepEqual(out, [0, 0, 0]);
  pointAt(line, 0, 3, 9, out);
  assert.deepEqual(out, [3, 0, 0]);
});

test('should fade a line out over its last stretch, so a line that dies in slow air beside a tyre dissolves instead of stopping on it', () => {
  const alpha = [...flowShape(flowOf([straight(0, 3.04)]), TAIL, 0.05).alpha];
  const n = alpha.length;
  assert.ok(alpha[n - 1] < 0.02, `ends at ${alpha[n - 1]}`);
  assert.ok(alpha[n - 4] < alpha[n - 10] && alpha[n - 10] < alpha[n - 20]);
  assert.ok(alpha[Math.round(n / 2)] > 0.6);
});

test('should keep how far each point is from its line end through a wing change, so arrows fade where the new shorter line ends', () => {
  const from = flowShape(flowOf([straight(0, 3)]), TAIL, 0.05);
  const to = flowShape(flowOf([straight(0, 2)]), TAIL, 0.05);
  const after = sampleBlend(blendShapes(from, to), 1);
  assert.ok(Math.abs(after.left[20] - 1) < 1e-5, `${after.left[20]}`);
  assert.ok(after.left[40] < 1e-5 && after.left[50] === 0);
});
