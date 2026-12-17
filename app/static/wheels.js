export const SPINNING = new Set(['tire', 'rim', 'disc']);
const MARGIN = 0.02;
export const SHUTTER = 1 / 60;
export const MAX_SMEAR = 0.6; // radians: about one spoke gap; wider spreads the copies apart and shows each spoke
export const FULL_TURN = 2 * Math.PI;
const MIN_SMEAR = 0.02;

export function wheelOf([x, y, z], wheels) {
  return wheels.findIndex((w) => y >= w.y0 - MARGIN && y <= w.y1 + MARGIN
    && (x - w.x) ** 2 + (z - w.z) ** 2 <= (w.radius + MARGIN) ** 2);
}

export function beyondRim([x, , z], wheel) {
  return (x - wheel.x) ** 2 + (z - wheel.z) ** 2 > (wheel.tyre ?? wheel.radius) ** 2;
}

export const RIM_SPIN = 4 * Math.PI; // rad/s: real rims at speed turn ~45 deg a frame and strobe; two turns a second glide under the blur

export function rimTurn(speed, radius, seconds) {
  return -Math.min(speed / radius, RIM_SPIN) * seconds;
}

export function roadShift(simTime, tile) {
  return (((-simTime / tile) % 1) + 1) % 1;
}

export function travel(kmh, seconds) {
  return (kmh / 3.6) * seconds;
}

export function blurAngles(angle, omega, shutter, copies, maxSmear = MAX_SMEAR) {
  const span = Math.min(Math.abs(omega) * shutter, maxSmear);
  if (span < MIN_SMEAR) return [];
  if (span >= FULL_TURN) return Array.from({ length: copies }, (_, k) => (FULL_TURN * k) / copies);
  return Array.from({ length: copies }, (_, k) => angle + (span * k) / (copies - 1));
}
