import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BLUR, FULL_TURN, GHOSTS, beyondRim, roadShift, spinWheels, travel, wheelOf } from '../../app/static/wheels.js';

const WHEELS = [
  { x: 1.0, z: 0.35, radius: 0.35, y0: -0.95, y1: -0.65 },
  { x: 1.0, z: 0.35, radius: 0.35, y0: 0.65, y1: 0.95 },
  { x: 3.5, z: 0.36, radius: 0.36, y0: -0.95, y1: -0.65 },
  { x: 3.5, z: 0.36, radius: 0.36, y0: 0.65, y1: 0.95 },
];

test('should find which wheel a point of a tyre or rim belongs to', () => {
  assert.equal(wheelOf([1.0, 0.8, 0.05], WHEELS), 1);
  assert.equal(wheelOf([3.7, -0.7, 0.5], WHEELS), 2);
});

test('should leave points outside every wheel unassigned', () => {
  assert.equal(wheelOf([1.0, 0.8, 0.9], WHEELS), -1);
  assert.equal(wheelOf([2.2, 0.8, 0.3], WHEELS), -1);
  assert.equal(wheelOf([1.0, 0.0, 0.35], WHEELS), -1);
});

test('should scroll the road toward the tail at the speed of the air', () => {
  assert.equal(roadShift(3, 12), 0.75);
  assert.equal(roadShift(15, 12), 0.75);
  assert.equal(roadShift(0, 12), 0);
});

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

test('should move the road at the real speed of the car', () => {
  near(travel(300, 1), 300 / 3.6);
  near(travel(200, 0.5), 200 / 7.2);
});

test('should treat the part of a wheel mesh past the rim edge as tyre', () => {
  const wheel = { ...WHEELS[0], tyre: 0.24 };
  assert.equal(beyondRim([1.0, -0.8, 0.35 + 0.3], wheel), true);
  assert.equal(beyondRim([1.0 + 0.2, -0.8, 0.35], wheel), false);
});

test('should keep a whole wheel mesh as rim when the tyre edge is unknown', () => {
  assert.equal(beyondRim([1.0, -0.8, 0.35 + 0.3], WHEELS[0]), false);
});

const blurredCar = () => ({
  wheels: [{
    blurs: Object.keys(BLUR).map(() => ({
      parts: [{ visible: true }],
      ghosts: Array.from({ length: GHOSTS }, () => ({ visible: false, rotation: { y: 0 } })),
    })),
  }],
});
const pose = (car) => car.wheels.flatMap((w) => w.blurs.map((b) => [b.parts.map((p) => p.visible), b.ghosts.map((g) => [g.visible, g.rotation.y])]));

test('should draw every spinning wheel the same way frame after frame, so rims never crawl or flicker', () => {
  const car = blurredCar();
  spinWheels(car, 88.9);
  const first = JSON.stringify(pose(car));
  for (let i = 0; i < 7; i++) spinWheels(car, 88.9);
  assert.equal(JSON.stringify(pose(car)), first);
});

test('should spread the blur copies evenly across one spoke gap for any rim from 3 to 12 spokes', () => {
  const car = blurredCar();
  spinWheels(car, 16.7);
  car.wheels[0].blurs.forEach((b) => {
    for (let spokes = 3; spokes <= 12; spokes++) {
      const gap = FULL_TURN / spokes;
      const at = b.ghosts.map((g) => ((g.rotation.y % gap) + gap) % gap).sort((x, y) => x - y);
      const widest = Math.max(...at.map((a, i) => (i ? a - at[i - 1] : a + gap - at.at(-1))));
      assert.ok(widest < (1.01 * gap) / GHOSTS, `${spokes} spokes leave a gap of ${widest.toFixed(3)} rad`);
    }
  });
});

test('should draw the rim blur last, so its haze covers the brake disc and the far tyre wall behind it', () => {
  assert.equal(Object.keys(BLUR).at(-1), 'rim');
});

test('should show the wheel sharp and unblurred when the air is still', () => {
  const car = blurredCar();
  spinWheels(car, 0);
  car.wheels[0].blurs.forEach((b) => assert.ok(b.parts.every((p) => p.visible) && b.ghosts.every((g) => !g.visible)));
});
