import assert from 'node:assert/strict';
import { test } from 'node:test';
import { FULL_TURN, MAX_SMEAR, RIM_SPIN, beyondRim, blurAngles, rimTurn, roadShift, travel, wheelOf } from '../../app/static/wheels.js';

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

test('should turn the top of the wheel toward the nose like a car driving forward', () => {
  assert.ok(0.35 * Math.sin(rimTurn(1, 0.35, 0.1)) < 0);
});

test('should roll a slow wheel exactly as far as the road moves', () => {
  assert.ok(Math.abs(rimTurn(2.0, 0.4, 0.1) * 0.4 + 0.2) < 1e-12);
});

test('should turn a fast rim at a calm rate its blur covers every frame, even at 30 fps', () => {
  assert.ok(Math.abs(rimTurn(55.6, 0.35, 1 / 60) + RIM_SPIN / 60) < 1e-12);
  assert.ok(RIM_SPIN / 30 < MAX_SMEAR);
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

test('should smear the rim back over the turn it made while the shutter was open', () => {
  const angles = blurAngles(1, 30, 1 / 60, 6);
  assert.equal(angles.length, 6);
  near(angles[0], 1);
  near(angles[5], 1.5);
  near(angles[2] - angles[1], 0.1);
});

test('should cap the smear once the spokes already blur into a disc', () => {
  near(blurAngles(0, 1000, 1 / 60, 12).at(-1), MAX_SMEAR);
});

test('should keep a slow wheel sharp', () => {
  assert.deepEqual(blurAngles(0, 0.5, 1 / 60, 12), []);
});

test('should smear a tyre over the whole shutter, past the one-spoke limit of a rim', () => {
  near(blurAngles(0, 100, 1 / 60, 12, FULL_TURN).at(-1), 100 / 60);
});

test('should spread a fully smeared tyre evenly round one turn without doubling a copy', () => {
  const angles = blurAngles(0, 1000, 1 / 60, 12, FULL_TURN);
  near(angles[1] - angles[0], FULL_TURN / 12);
  near(angles.at(-1), (FULL_TURN * 11) / 12);
});

test('should hold a fully smeared tyre still, so its lettering reads as a steady ring instead of crawling round', () => {
  assert.deepEqual(blurAngles(0.3, 1000, 1 / 60, 12, FULL_TURN), blurAngles(1.1, 1000, 1 / 60, 12, FULL_TURN));
});

test('should treat the part of a wheel mesh past the rim edge as tyre', () => {
  const wheel = { ...WHEELS[0], tyre: 0.24 };
  assert.equal(beyondRim([1.0, -0.8, 0.35 + 0.3], wheel), true);
  assert.equal(beyondRim([1.0 + 0.2, -0.8, 0.35], wheel), false);
});

test('should keep a whole wheel mesh as rim when the tyre edge is unknown', () => {
  assert.equal(beyondRim([1.0, -0.8, 0.35 + 0.3], WHEELS[0]), false);
});
