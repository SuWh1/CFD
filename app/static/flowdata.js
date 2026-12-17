export function parseFlow(buffer) {
  const n = new DataView(buffer).getUint32(0, true);
  const header = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, n)));
  const total = header.counts.reduce((a, b) => a + b, 0);
  const points = new Float32Array(buffer, 4 + n, total * 3);
  const speed = new Float32Array(buffer, 4 + n + total * 12, total);
  return { header, points, speed };
}

const RANGE_LIMIT = 200;

export function parseRange(loText, hiText) {
  if (String(loText).trim() === '' || String(hiText).trim() === '') return null;
  const lo = Number(loText);
  const hi = Number(hiText);
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || lo < 0 || hi > RANGE_LIMIT || lo >= hi) return null;
  return [lo, hi];
}

export function rampColour(stops, t) {
  const u = Math.min(Math.max(t, 0), 1);
  for (let i = 1; i < stops.length; i++) {
    const [p1, c1] = stops[i];
    const [p0, c0] = stops[i - 1];
    if (u <= p1) {
      const k = (u - p0) / (p1 - p0 || 1);
      return c0.map((c, j) => c + (c1[j] - c) * k);
    }
  }
  return stops[stops.length - 1][1];
}

export function colourTable(meta, size = 256) {
  const [lo, hi] = meta.velocity;
  const table = new Float32Array(size * 3);
  for (let i = 0; i < size; i++) table.set(rampColour(meta.stops, i / (size - 1)), i * 3);
  const scale = (size - 1) / (hi - lo);
  return { table, offset: (mps) => 3 * Math.min(Math.max(Math.round((mps - lo) * scale), 0), size - 1) };
}

export function velocityColour(meta, metresPerSecond) {
  const [lo, hi] = meta.velocity;
  return rampColour(meta.stops, (metresPerSecond - lo) / (hi - lo));
}

const AIR_DENSITY = 1.225;

export function forceReadout({ source, lift, drag }, metresPerSecond) {
  const q = AIR_DENSITY * metresPerSecond * metresPerSecond;
  const newtons = q * lift;
  return source === 'cfd'
    ? {
        newtons: Math.abs(newtons),
        label: newtons < 0 ? 'Lift · whole car' : 'Downforce · whole car',
        note: `drag ${((q * drag) / 1000).toFixed(2)} kN · CFD`,
      }
    : { newtons, label: 'Rear-wing downforce', note: 'estimate' };
}
