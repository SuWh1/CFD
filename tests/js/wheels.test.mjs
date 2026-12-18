import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  BLUR, FULL_TURN, GHOSTS, beyondRim, roadShift, MAX_POSES, posesFor, rideAt, rimMotion, shadeLine, spinWheels, travel, wheelOf,
} from '../../app/static/wheels.js';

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
    blurred: false, angle: 0, arc: 0,
    blurs: Object.values(BLUR).map(() => ({
      parts: [{ visible: true }],
      ghosts: Array.from({ length: GHOSTS }, () => ({ visible: false, rotation: { y: 0 } })),
    })),
  }],
});
const steady = (car) => car.wheels[0].blurs;
const turnIn = (speed, seconds) => {
  const car = blurredCar();
  spinWheels(car, speed, seconds);
  return -car.wheels[0].angle;
};

test('should turn the rim forward, visibly faster the faster the car goes', () => {
  assert.ok(turnIn(16.7, 1 / 60) > 0);
  assert.ok(turnIn(16.7, 1 / 60) < turnIn(33.3, 1 / 60) && turnIn(33.3, 1 / 60) < turnIn(88.9, 1 / 60));
  near(turnIn(55.6, 1 / 120) * 2, turnIn(55.6, 1 / 60));
});

test('should never turn the rim backwards, even when the first frame reports a slightly negative time step', () => {
  assert.ok(turnIn(55.6, -0.004) >= 0);
});

test('should smear the rim further the faster the car goes, never past a full turn', () => {
  const arcs = [16.7, 33.3, 55.6, 88.9, 200].map((speed) => rimMotion(speed).arc);
  arcs.slice(1).forEach((arc, i) => assert.ok(arc >= arcs[i]));
  assert.ok(arcs[0] < Math.PI / 6, 'spokes still show at 60 km/h');
  assert.ok(arcs[3] > Math.PI, 'a blur at 320 km/h');
  assert.ok(arcs.every((arc) => arc <= FULL_TURN));
});

test('should keep the rim turning slowly enough per frame that its smear always overlaps the last frame', () => {
  [16.7, 33.3, 55.6, 88.9].forEach((speed) => {
    const { rate, arc } = rimMotion(speed);
    assert.ok(rate / 60 < arc, `${speed} m/s`);
  });
});

test('should draw the rim at several real angles across the smear, weighted to add up to one', () => {
  [0.17, 0.7, 1.9, 5].forEach((arc) => {
    const { poses } = posesFor(-3.21, arc);
    assert.ok(poses.length >= 2 && poses.length <= MAX_POSES, `${poses.length} poses`);
    near(poses.reduce((sum, p) => sum + p.weight, 0), 1);
    poses.forEach((p) => assert.ok(Math.abs(p.at + 3.21) <= Math.max(arc, 2 * posesFor(-3.21, arc).spacing) / 2 + 1e-9));
  });
});

test('should keep the rim poses on fixed angles as the rim turns, so a pose looks the same every frame', () => {
  const before = posesFor(-3.21, 0.7).poses.map((p) => p.at);
  const after = posesFor(-3.21 - 0.7 / 4, 0.7).poses.map((p) => p.at);
  const shared = after.filter((at) => before.some((b) => Math.abs(b - at) < 1e-12));
  assert.ok(shared.length >= before.length / 2, `${shared.length} of ${before.length} poses kept`);
});

test('should keep the rim poses in place while the speed changes a little, even after many turns', () => {
  const before = posesFor(-200, 0.7).poses.map((p) => p.at);
  const after = posesFor(-200, 0.7 * 1.001).poses.map((p) => p.at);
  const shared = after.filter((at) => before.some((b) => Math.abs(b - at) < 1e-9));
  assert.ok(shared.length >= before.length - 1, `${shared.length} of ${before.length} poses kept`);
});

test('should still draw the rim when the car barely moves', () => {
  [-1.234, 0].forEach((angle) => {
    const { poses } = posesFor(angle, 1e-6);
    assert.ok(poses.length >= 1);
    near(poses.reduce((sum, p) => sum + p.weight, 0), 1);
  });
});

test('should fade each pose in and out smoothly as the smear slides past it', () => {
  const weightAt = (angle, at) => posesFor(angle, 0.7).poses.find((p) => Math.abs(p.at - at) < 1e-12)?.weight ?? 0;
  const { at } = posesFor(-3.21, 0.7).poses[0];
  for (let k = 0; k < 40; k++) {
    const angle = -3.21 + (k * 0.7) / 200;
    assert.ok(Math.abs(weightAt(angle + 0.7 / 200, at) - weightAt(angle, at)) < 0.02, `jump at step ${k}`);
  }
});

test('should blur the rim whenever the car moves and show it sharp when still', () => {
  const car = blurredCar();
  spinWheels(car, 16.7, 1 / 60);
  assert.equal(car.wheels[0].blurred, true);
  spinWheels(car, 0, 1 / 60);
  assert.equal(car.wheels[0].blurred, false);
  assert.equal(rimMotion(0).arc, 0);
});

test('should hold the tyre and brake disc blur still as a steady ring', () => {
  const car = blurredCar();
  spinWheels(car, 88.9, 1 / 60);
  const first = JSON.stringify(steady(car).map((b) => b.ghosts.map((g) => g.rotation.y)));
  for (let i = 0; i < 5; i++) spinWheels(car, 88.9, 1 / 60);
  assert.equal(JSON.stringify(steady(car).map((b) => b.ghosts.map((g) => g.rotation.y))), first);
});

test('should spread a steady ring blur evenly across one spoke gap for any part with 3 to 12 spokes', () => {
  const car = blurredCar();
  spinWheels(car, 16.7, 1 / 60);
  steady(car).forEach((b) => {
    for (let spokes = 3; spokes <= 12; spokes++) {
      const gap = FULL_TURN / spokes;
      const at = b.ghosts.map((g) => ((g.rotation.y % gap) + gap) % gap).sort((x, y) => x - y);
      const widest = Math.max(...at.map((a, i) => (i ? a - at[i - 1] : a + gap - at.at(-1))));
      assert.ok(widest < (1.01 * gap) / GHOSTS, `${spokes} spokes leave a gap of ${widest.toFixed(3)} rad`);
    }
  });
});

test('should show the wheel sharp, unblurred and still when the air is still', () => {
  const car = blurredCar();
  spinWheels(car, 0, 1 / 60);
  assert.equal(car.wheels[0].blurred, false);
  car.wheels[0].blurs.forEach((b) => assert.ok(b.parts.every((p) => p.visible) && b.ghosts.every((g) => !g.visible)));
});

const shadeAlong = (y, eye) => {
  const xs = Array.from({ length: 81 }, (_, i) => -1 + i * 0.05);
  const out = new Float32Array(xs.length);
  shadeLine(Float32Array.from(xs.flatMap((x) => [x, y, 0.35])), 0, xs.length, eye, WHEELS, out);
  return (x) => out[Math.round((x + 1) / 0.05)];
};
const SIDE_EYE = [1.0, -6, 0.35];

test('should hide a line where a wheel stands between it and the camera', () => {
  const shade = shadeAlong(-0.4, SIDE_EYE);
  assert.equal(shade(1.0), 0);
  assert.equal(shade(-0.9), 1);
});

test('should fade a hidden line out before the tyre edge instead of cutting it there', () => {
  const shade = shadeAlong(-0.4, SIDE_EYE);
  assert.ok(shade(0.6) < 0.5, `edge shade ${shade(0.6)}`);
  for (let x = 0.0; x < 0.6; x += 0.05) assert.ok(shade(x) >= shade(x + 0.05), `fading at ${x.toFixed(2)}`);
  assert.ok(shade(1.5) < 1 && shade(1.8) === 1);
});

test('should keep a line that passes clear in front of a wheel fully visible', () => {
  const shade = shadeAlong(-1.3, SIDE_EYE);
  for (let x = -1; x <= 3; x += 0.05) assert.equal(shade(x), 1);
});

test('should hide a line that skims the tyre so it never looks painted on it', () => {
  assert.equal(shadeAlong(-0.97, SIDE_EYE)(1.0), 0);
});

test('should leave every line visible when there are no wheels to hide it', () => {
  const out = new Float32Array(3);
  shadeLine(Float32Array.from([1, -0.4, 0.35, 1.05, -0.4, 0.35, 1.1, -0.4, 0.35]), 0, 3, SIDE_EYE, [], out);
  assert.deepEqual([...out], [1, 1, 1]);
});

const RIDE = {
  drop: 0.1,
  parts: [],
  corners: [
    { from: [1.0, -0.8, 0.3], to: [1.0, -0.8, 0.35], scale: 0.9 },
    { from: [3.5, -0.8, 0.3], to: [3.5, -0.8, 0.37], scale: 0.95 },
  ],
};

test('should move a wheel point with its own corner, like the server does', () => {
  const a = rideAt([1.0, -0.8, -0.1], RIDE);
  const b = rideAt([3.6, -0.7, 0.3], RIDE);
  [[1.0, -0.8, 0.35 - 0.9 * 0.4], [3.5 + 0.095, -0.8 + 0.095, 0.37]].flat().forEach((v, i) => near([...a, ...b][i], v));
});

test('should stand the bottom of a resized tyre on the road', () => {
  near(rideAt([1.0, -0.8, 0.3 - 0.35 / 0.9], RIDE)[2], 0);
});
