export const FOV = 34;
const MIN_ASPECT = 1.4;

export function fitFov(aspect) {
  if (aspect >= MIN_ASPECT) return FOV;
  return (360 / Math.PI) * Math.atan((Math.tan((FOV * Math.PI) / 360) * MIN_ASPECT) / aspect);
}

const FIT = 0.62;
const MIN_SCALE = 0.25;

export function viewOffset(w, h, free) {
  const need = (FIT * Math.tan((FOV * Math.PI) / 360)) / Math.tan((fitFov(w / h) * Math.PI) / 360);
  const s = Math.min(1, Math.max(MIN_SCALE, (free.bottom - free.top) / (need * h)));
  return [w * s, h * s, (s * w) / 2 - (free.left + free.right) / 2, (s * h) / 2 - (free.top + free.bottom) / 2];
}

const GLIDE_RATE = 9;

export function glide(from, to, dt) {
  const k = 1 - Math.exp(-dt * GLIDE_RATE);
  const next = from.map((v, i) => v + (to[i] - v) * k);
  return next.every((v, i) => Math.abs(to[i] - v) < 0.5) ? [...to] : next;
}
