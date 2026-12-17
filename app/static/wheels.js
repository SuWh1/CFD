export const SPINNING = new Set(['tire', 'rim', 'disc']);
const MARGIN = 0.02;
export const SHUTTER = 1 / 60;
export const FULL_TURN = 2 * Math.PI;
export const GHOSTS = 13; // prime: spread round a full turn, the copies fall between the spokes of any rim with under 13
// the blurs are drawn in this order: the rim haze goes last so it covers the disc and far tyre wall behind it
export const BLUR = { disc: { solid: false }, tire: { solid: true }, rim: { solid: false } };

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

export function spinWheels(car, speed) {
  const blurred = speed > 0;
  car.wheels.forEach((w) => w.blurs.forEach((b) => {
    b.parts.forEach((p) => { p.visible = !blurred; });
    b.ghosts.forEach((ghost, k) => {
      ghost.visible = blurred;
      ghost.rotation.y = (FULL_TURN * k) / b.ghosts.length;
    });
  }));
}
