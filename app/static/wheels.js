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
const TUCK = 0.3; // m: a line this close in front of a wheel reads as cutting through it
const TUCK_PAST = 0.02;

export function wheelOf([x, y, z], wheels) {
  return wheels.findIndex((w) => y >= w.y0 - MARGIN && y <= w.y1 + MARGIN
    && (x - w.x) ** 2 + (z - w.z) ** 2 <= (w.radius + MARGIN) ** 2);
}

export function beyondRim([x, , z], wheel) {
  return (x - wheel.x) ** 2 + (z - wheel.z) ** 2 > (wheel.tyre ?? wheel.radius) ** 2;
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

function rayExit(w, [ex, ey, ez], dx, dy, dz) {
  const ox = ex - w.x;
  const oz = ez - w.z;
  const a = dx * dx + dz * dz;
  const b = dx * ox + dz * oz;
  const c = ox * ox + oz * oz - w.radius ** 2;
  let enter = -Infinity;
  let exit = Infinity;
  if (a > 1e-12) {
    const s = Math.sqrt(b * b - a * c);
    enter = (-b - s) / a;
    exit = (-b + s) / a;
  } else if (c >= 0) return -Infinity;
  if (Math.abs(dy) > 1e-12) {
    const p = (Math.min(w.y0, w.y1) - ey) / dy;
    const q = (Math.max(w.y0, w.y1) - ey) / dy;
    enter = Math.max(enter, Math.min(p, q));
    exit = Math.min(exit, Math.max(p, q));
  } else if (ey < Math.min(w.y0, w.y1) || ey > Math.max(w.y0, w.y1)) return -Infinity;
  return enter < exit ? exit : -Infinity;
}

function gap(w, src, i) {
  const y = src[i * 3 + 1];
  const out = Math.max(Math.min(w.y0, w.y1) - y, y - Math.max(w.y0, w.y1), 0);
  return Math.hypot(Math.max(Math.hypot(src[i * 3] - w.x, src[i * 3 + 2] - w.z) - w.radius, 0), out);
}

function sight(src, i, eye, w) {
  const dx = src[i * 3] - eye[0];
  const dy = src[i * 3 + 1] - eye[1];
  const dz = src[i * 3 + 2] - eye[2];
  const len = Math.hypot(dx, dy, dz);
  return { dx, dy, dz, len, exit: rayExit(w, eye, dx / len, dy / len, dz / len) };
}

function wheelAhead(src, i, eye, wheels) {
  let best = -1;
  wheels.forEach((w, k) => {
    const { len, exit } = sight(src, i, eye, w);
    if (exit > len && (best < 0 || gap(w, src, i) < gap(wheels[best], src, i))) best = k;
  });
  return best;
}

export function tuckLine(src, start, count, eye, wheels, dst) {
  const end = start + count;
  const close = wheels.filter((w) => {
    for (let k = start; k < end; k++) if (gap(w, src, k) < TUCK) return true;
    return false;
  });
  if (!close.length) return;
  let i = start;
  while (i < end) {
    const w = wheelAhead(src, i, eye, close);
    let j = i + 1;
    if (w >= 0) {
      let near = gap(close[w], src, i);
      while (j < end && wheelAhead(src, j, eye, close) === w) near = Math.min(near, gap(close[w], src, j++));
      for (let k = i; k < j && near < TUCK; k++) {
        const { dx, dy, dz, len, exit } = sight(src, k, eye, close[w]);
        const t = (exit + TUCK_PAST) / len;
        dst[k * 3] = eye[0] + dx * t;
        dst[k * 3 + 1] = eye[1] + dy * t;
        dst[k * 3 + 2] = eye[2] + dz * t;
      }
    }
    i = j;
  }
}
