import { test } from 'node:test';
import assert from 'node:assert/strict';
import { FOV, fitFov, glide, viewOffset } from '../../app/static/framing.js';

const halfWidth = (fov, aspect) => Math.tan((fov * Math.PI) / 360) * aspect;

test('should keep the base field of view on wide screens', () => {
  assert.equal(fitFov(1.6), FOV);
});

test('should widen the field of view on a phone so the car keeps its width', () => {
  const phone = fitFov(390 / 844);
  assert.ok(phone > FOV);
  assert.ok(Math.abs(halfWidth(phone, 390 / 844) - halfWidth(FOV, 1.4)) < 1e-9);
});

test('should centre the car in the space the panels leave free', () => {
  assert.deepEqual(viewOffset(1600, 1000, { left: 368, right: 1480, top: 0, bottom: 920 }), [1600, 1000, -124, 40]);
});

test('should not shift the view when nothing covers the screen', () => {
  assert.deepEqual(viewOffset(1600, 1000, { left: 0, right: 1600, top: 0, bottom: 1000 }), [1600, 1000, 0, 0]);
});

test('should zoom out so the car fits a short free space, centred in it', () => {
  const [fullW, fullH, x, y] = viewOffset(1288, 683, { left: 0, right: 1288, top: 160, bottom: 362 });
  const scale = fullH / 683;
  assert.ok(scale > 0.45 && scale < 0.5, String(scale));
  assert.ok(Math.abs(fullW / fullH - 1288 / 683) < 1e-9);
  assert.ok(Math.abs(fullW / 2 - x - 644) < 1e-9);
  assert.ok(Math.abs(fullH / 2 - y - 261) < 1e-9);
});

test('should keep the car its normal size on a phone with the bar showing', () => {
  const [, fullH] = viewOffset(390, 844, { left: 0, right: 390, top: 140, bottom: 678 });
  assert.equal(fullH, 844);
});

test('should move the view part of the way to its new place each frame', () => {
  const [x, y] = glide([0, 0], [100, -40], 1 / 60);
  assert.ok(x > 0 && x < 100, String(x));
  assert.ok(y < 0 && y > -40, String(y));
});

test('should land exactly on the new place once it is within half a pixel', () => {
  assert.deepEqual(glide([99.8, -39.7], [100, -40], 1 / 60), [100, -40]);
});

test('should leave the view still when it is already in place', () => {
  assert.deepEqual(glide([12, 5], [12, 5], 1 / 60), [12, 5]);
});

test('should keep the car at least a quarter size when the panels leave no room', () => {
  const [fullW, fullH] = viewOffset(844, 390, { left: 0, right: 844, top: 150, bottom: 110 });
  assert.equal(fullH, 390 * 0.25);
  assert.equal(fullW, 844 * 0.25);
});
