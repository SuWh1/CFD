import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  BLUR, FULL_TURN, GHOSTS, beyondRim, roadShift, MAX_POSES, posesFor, rimMotion, spinWheels, travel, tuckLine, wheelOf,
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

const tucked = (point, eye) => {
  const out = Float32Array.from(point);
  tuckLine(Float32Array.from(point), 0, 1, eye, WHEELS, out);
  return { moved: out.some((v, i) => v !== Math.fround(point[i])), out: [...out] };
};
const onRay = (eye, a, b) => {
  const u = a.map((v, i) => v - eye[i]);
  const w = b.map((v, i) => v - eye[i]);
  const cross = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
  return Math.hypot(...cross) / (Math.hypot(...u) * Math.hypot(...w)) < 1e-5 && u[0] * w[0] + u[1] * w[1] + u[2] * w[2] > 0;
};
const inWheel = ([x, y, z], w) => Math.hypot(x - w.x, z - w.z) < w.radius && y > Math.min(w.y0, w.y1) && y < Math.max(w.y0, w.y1);
const behindWheel = (eye, point, w) => !inWheel(point, w)
  && Array.from({ length: 99 }, (_, i) => eye.map((e, j) => e + ((point[j] - e) * (i + 1)) / 100)).some((p) => inWheel(p, w));
const tuckedBehind = (point, eye, w) => {
  const { moved, out } = tucked(point, eye);
  return moved && onRay(eye, point, out) && behindWheel(eye, out, w);
};

test('should tuck a line point skimming just outside a wheel face behind the wheel, on the same line of sight', () => {
  assert.ok(tuckedBehind([1.05, -1.05, 0.4], [-2, -5, 1.2], WHEELS[0]));
});

test('should tuck points beside the right wheels the same way when the camera is on the right', () => {
  assert.ok(tuckedBehind([1.0, 1.0, 0.3], [0, 5, 1], WHEELS[1]));
});

test('should tuck a line point just ahead of the tread when the camera looks at the tread', () => {
  assert.ok(tuckedBehind([0.55, -0.8, 0.35], [-3, -0.8, 0.35], WHEELS[0]));
  assert.ok(tuckedBehind([1.0, -0.8, 0.8], [1.0, -0.8, 9], WHEELS[0]));
});

test('should tuck a line point inside the wheel dish behind the wheel', () => {
  assert.ok(tuckedBehind([1.0, -0.9, 0.35], [-2, -5, 1.2], WHEELS[0]));
});

test('should leave line points alone when they are well clear of a wheel or beside it rather than in front', () => {
  assert.equal(tucked([1.0, -1.35, 0.4], [-2, -5, 1.2]).moved, false);
  assert.equal(tucked([1.5, -1.0, 0.4], [-2, -5, 1.2]).moved, false);
  assert.equal(tucked([2.2, -1.0, 0.4], [-2, -5, 1.2]).moved, false);
});

test('should leave line points alone when the wheel already stands between them and the camera', () => {
  assert.equal(tucked([1.0, -1.0, 0.4], [1, 5, 1]).moved, false);
  assert.equal(tucked([1.0, -1.0, 0.4], [1.0, -1.0, 9]).moved, false);
});

const sweep = (eye, yAt) => {
  const xs = Array.from({ length: 29 }, (_, i) => 0.3 + i * 0.05);
  const src = Float32Array.from(xs.flatMap((x) => [x, yAt(x), 0.35]));
  const out = Float32Array.from(src);
  tuckLine(src, 0, xs.length, eye, WHEELS, out);
  const point = (a, k) => [a[k * 3], a[k * 3 + 1], a[k * 3 + 2]];
  const ahead = (k) => Array.from({ length: 200 }, (_, i) => point(src, k).map((v, j) => v + ((v - eye[j]) * (i + 1)) / 100)).some((q) => inWheel(q, WHEELS[0]));
  return xs.map((_, k) => ({ ahead: ahead(k), moved: point(out, k).some((v, j) => v !== src[k * 3 + j]), behind: behindWheel(eye, point(out, k), WHEELS[0]) }));
};

test('should hide the whole stretch of a line in front of a wheel once any of it comes close, so it never ends mid-tyre', () => {
  const run = sweep([1.0, -6, 0.35], (x) => -1.5 + (x - 0.3) * 0.32);
  assert.ok(run.some((p) => p.ahead));
  run.forEach((p, k) => {
    assert.equal(p.moved, p.ahead, `point ${k}`);
    if (p.moved) assert.ok(p.behind, `point ${k} lands behind the wheel`);
  });
});

test('should keep a line whole when it passes well clear in front of a wheel', () => {
  const run = sweep([1.0, -6, 0.35], () => -1.4);
  assert.ok(run.some((p) => p.ahead));
  assert.ok(run.every((p) => !p.moved));
});
