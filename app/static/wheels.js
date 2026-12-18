export const SPINNING = new Set(['tire', 'rim', 'disc']);
const MARGIN = 0.02;
export const SHUTTER = 1 / 60;
export const FULL_TURN = 2 * Math.PI;
export const GHOSTS = 13; // prime: spread round a full turn, the copies fall between the vents of any disc with under 13
export const BLUR = {
  disc: { solid: false },
  tire: { solid: true },
};
const BLUR_SPEED = 145; // m/s: the rim would smear round a whole turn here, past top speed
const SMEAR_GROWTH = 1.2; // smear grows a little faster than speed: spokes read at 60 km/h and melt by 320
const STEP_SHARE = 1 / 6; // a frame's turn as a share of the smear: small enough that the spokes left in the smear glide, never strobe
export const MAX_POSES = 16;
const POSE_GAP = Math.PI / 90; // rad: drawn rim angles are never closer than this, finer adds cost but no smoothness
const SKIM = 0.05; // m: a line this close in front of a tyre looks painted on it
const FADE = 0.3;

export function wheelOf([x, y, z], wheels) {
  return wheels.findIndex((w) => y >= w.y0 - MARGIN && y <= w.y1 + MARGIN
    && (x - w.x) ** 2 + (z - w.z) ** 2 <= (w.radius + MARGIN) ** 2);
}

export function beyondRim([x, , z], wheel) {
  return (x - wheel.x) ** 2 + (z - wheel.z) ** 2 > (wheel.tyre ?? wheel.radius) ** 2;
}

export function rideAt(point, ride) {
  const gap = (c) => (point[0] - c.from[0]) ** 2 + (point[1] - c.from[1]) ** 2 + (point[2] - c.from[2]) ** 2;
  const near = ride.corners.reduce((best, c) => (gap(c) < gap(best) ? c : best));
  return point.map((v, i) => near.to[i] + near.scale * (v - near.from[i]));
}

export function roadShift(simTime, tile) {
  return (((-simTime / tile) % 1) + 1) % 1;
}

export function travel(kmh, seconds) {
  return (kmh / 3.6) * seconds;
}

export function rimMotion(speed) {
  const arc = Math.min(FULL_TURN, FULL_TURN * (speed / BLUR_SPEED) ** SMEAR_GROWTH);
  return { arc, rate: (arc * STEP_SHARE) / SHUTTER };
}

export function posesFor(angle, arc) {
  const spacing = POSE_GAP * 2 ** Math.max(0, Math.ceil(Math.log2(arc / (POSE_GAP * MAX_POSES))));
  const span = Math.max(arc, 2 * spacing);
  const first = Math.ceil((angle - span / 2) / spacing);
  const count = Math.floor((angle + span / 2) / spacing) - first + 1;
  const poses = Array.from({ length: count }, (_, i) => (first + i) * spacing)
    .map((at) => ({ at, weight: 1 - Math.cos(FULL_TURN * ((at - angle) / span + 0.5)) }))
    .filter((p) => p.weight > 0);
  const total = poses.reduce((sum, p) => sum + p.weight, 0);
  return { spacing, poses: poses.map((p) => ({ ...p, weight: p.weight / total })) };
}

export function spinWheels(car, speed, seconds) {
  const blurred = speed > 0;
  const { arc, rate } = rimMotion(speed);
  car.wheels.forEach((w) => {
    w.blurred = blurred;
    w.arc = arc;
    w.angle -= rate * Math.max(seconds, 0);
    w.blurs.forEach((b) => {
      b.parts.forEach((p) => { p.visible = !blurred; });
      b.ghosts.forEach((ghost, k) => {
        ghost.visible = blurred;
        ghost.rotation.y = (FULL_TURN * k) / b.ghosts.length;
      });
    });
  });
}

function rayHit(w, [ex, ey, ez], dx, dy, dz) {
  const ox = ex - w.x;
  const oz = ez - w.z;
  const a = dx * dx + dz * dz;
  const b = dx * ox + dz * oz;
  const c = ox * ox + oz * oz - w.radius ** 2;
  let enter = -Infinity;
  let exit = Infinity;
  if (a > 1e-12) {
    const disc = b * b - a * c;
    if (disc < 0) return null;
    enter = (-b - Math.sqrt(disc)) / a;
    exit = (-b + Math.sqrt(disc)) / a;
  } else if (c >= 0) return null;
  if (Math.abs(dy) > 1e-12) {
    const p = (Math.min(w.y0, w.y1) - ey) / dy;
    const q = (Math.max(w.y0, w.y1) - ey) / dy;
    enter = Math.max(enter, Math.min(p, q));
    exit = Math.min(exit, Math.max(p, q));
  } else if (ey < Math.min(w.y0, w.y1) || ey > Math.max(w.y0, w.y1)) return null;
  return enter < exit && exit > 0 ? { enter, exit } : null;
}

function gap(w, src, i) {
  const y = src[i * 3 + 1];
  const out = Math.max(Math.min(w.y0, w.y1) - y, y - Math.max(w.y0, w.y1), 0);
  const radial = Math.max(Math.sqrt((src[i * 3] - w.x) ** 2 + (src[i * 3 + 2] - w.z) ** 2) - w.radius, 0);
  return Math.sqrt(radial * radial + out * out);
}

function hides(w, src, i, eye) {
  const dx = src[i * 3] - eye[0];
  const dy = src[i * 3 + 1] - eye[1];
  const dz = src[i * 3 + 2] - eye[2];
  const len = Math.sqrt(dx * dx + dy * dy + dz * dz);
  const cx = w.x - eye[0];
  const cy = (w.y0 + w.y1) / 2 - eye[1];
  const cz = w.z - eye[2];
  const along = (cx * dx + cy * dy + cz * dz) / len;
  if (cx * cx + cy * cy + cz * cz - along * along > w.radius ** 2 + ((w.y1 - w.y0) / 2) ** 2) return false;
  const hit = rayHit(w, eye, dx / len, dy / len, dz / len);
  return hit !== null && (hit.enter < len || gap(w, src, i) < SKIM);
}

function step(src, i) {
  return Math.sqrt((src[i * 3 + 3] - src[i * 3]) ** 2 + (src[i * 3 + 4] - src[i * 3 + 1]) ** 2 + (src[i * 3 + 5] - src[i * 3 + 2]) ** 2);
}

export function shadeLine(src, start, count, eye, wheels, out) {
  const end = start + count;
  let since = Infinity;
  for (let i = start; i < end; i++) {
    if (i > start) since += step(src, i - 1);
    if (wheels.some((w) => hides(w, src, i, eye))) since = 0;
    out[i] = since;
  }
  let until = Infinity;
  for (let i = end - 1; i >= start; i--) {
    if (i < end - 1) until += step(src, i);
    if (out[i] === 0) until = 0;
    out[i] = Math.min(Math.min(out[i], until) / FADE, 1);
  }
}
