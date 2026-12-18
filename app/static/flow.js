import * as THREE from 'three';
import { colourTable } from './flowdata.js';
import { pointAt, ramp, unitHash } from './shape.js';
import { shadeLine } from './wheels.js';

const SPACING = 2.0;
const PERIOD = 20;
const ARROW_SHARE = 0.5;
const WAKE_FADE = 1.6;
const TRAIL = 6;
const TRAIL_GLOW = 0.55;

function sideGeometry(shape, side, position, colour) {
  const order = [...shape.keys.keys()].filter((k) => shape.side[k] === side).sort((p, q) => shape.rank[p] - shape.rank[q]);
  const index = [];
  const ends = [];
  for (const k of order) {
    const first = shape.starts[k];
    for (let i = first; i < first + shape.counts[k] - 1; i++) index.push(i, i + 1);
    ends.push(index.length);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', position);
  g.setAttribute('color', colour);
  g.setIndex(index);
  g.userData = { ranks: Float32Array.from(order, (k) => shape.rank[k]), ends: Int32Array.from(ends) };
  return g;
}

export function buildLines(shape) {
  const material = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, toneMapped: false });
  const position = new THREE.BufferAttribute(new Float32Array(shape.points.length), 3).setUsage(THREE.DynamicDrawUsage);
  const colour = new THREE.BufferAttribute(new Float32Array(shape.speed.length * 4), 4).setUsage(THREE.DynamicDrawUsage);
  const group = new THREE.Group();
  group.userData = { material, position, colour, shade: new Float32Array(shape.speed.length).fill(1) };
  for (const side of [-1, 0, 1]) {
    const lines = new THREE.LineSegments(sideGeometry(shape, side, position, colour), material);
    lines.userData.side = side;
    lines.frustumCulled = false;
    group.add(lines);
  }
  return group;
}

export function paintLines(group, shape, meta, inletMs) {
  const { position, colour } = group.userData;
  const { table, offset } = colourTable(meta);
  const out = colour.array;
  position.array.set(shape.points);
  for (let i = 0; i < shape.speed.length; i++) {
    const o = offset(shape.speed[i] * inletMs);
    out[i * 4] = table[o];
    out[i * 4 + 1] = table[o + 1];
    out[i * 4 + 2] = table[o + 2];
    out[i * 4 + 3] = shape.alpha[i];
  }
  position.needsUpdate = true;
  colour.needsUpdate = true;
  group.userData.painted = true;
}

export function shadeLines(group, shape, eye, wheels) {
  const { colour, shade } = group.userData;
  shape.starts.forEach((start, k) => shadeLine(shape.points, start, shape.counts[k], eye, wheels, shade));
  for (let i = 0; i < shade.length; i++) colour.array[i * 4 + 3] = shape.alpha[i] * shade[i];
  colour.needsUpdate = true;
  group.userData.painted = false;
}

export function setDensity(group, fraction) {
  for (const lines of group.children) {
    const { ranks, ends } = lines.geometry.userData;
    let k = 0;
    while (k < ranks.length && ranks[k] < fraction) k++;
    lines.geometry.setDrawRange(0, k ? ends[k - 1] : 0);
  }
}

export function cameraSide(camera) {
  const y = camera.position.y;
  return y < -1.2 ? -1 : y > 1.2 ? 1 : 0;
}

export function hideSide(group, side) {
  group.children.forEach((lines) => { lines.visible = side === 0 || lines.userData.side !== side; });
}

export class Arrows {
  constructor(shape, carLength) {
    this.tracks = [];
    this.wakeEnd = carLength + WAKE_FADE;
    this.cutoff = 1;
    shape.keys.forEach((key, k) => {
      if (shape.counts[k] < 4 || unitHash(`${key}:arrows`) >= ARROW_SHARE) return;
      for (let j = 0; j < PERIOD / SPACING; j++) {
        this.tracks.push({ line: k, start: shape.starts[k], count: shape.counts[k], side: shape.side[k], rank: shape.rank[k], phase: (j + unitHash(`arrows:${key}`) + 0.7 * unitHash(`${j}:${key}`)) * SPACING });
      }
    });
    const cone = new THREE.ConeGeometry(0.011, 0.07, 8).rotateZ(-Math.PI / 2);
    const glow = { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false };
    this.heads = new THREE.InstancedMesh(cone, new THREE.MeshBasicMaterial({ color: 0xffffff, ...glow }), this.tracks.length);
    this.heads.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.heads.frustumCulled = false;
    this.heads.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(this.tracks.length * 3), 3);
    const trail = new THREE.BufferGeometry();
    const vertices = this.tracks.length * TRAIL * 2 * 3;
    trail.setAttribute('position', new THREE.BufferAttribute(new Float32Array(vertices), 3).setUsage(THREE.DynamicDrawUsage));
    trail.setAttribute('color', new THREE.BufferAttribute(new Float32Array(vertices), 3).setUsage(THREE.DynamicDrawUsage));
    this.trail = new THREE.LineSegments(trail, new THREE.LineBasicMaterial({ vertexColors: true, ...glow }));
    this.trail.frustumCulled = false;
    this.mesh = new THREE.Group().add(this.heads, this.trail);
    this.ring = Array.from({ length: TRAIL + 1 }, () => [0, 0, 0]);
    this.tmp = { m: new THREE.Matrix4(), q: new THREE.Quaternion(), d: new THREE.Vector3(), x: new THREE.Vector3(1, 0, 0), p: new THREE.Vector3(), s: new THREE.Vector3(1, 1, 1), c: new THREE.Color() };
  }

  setDensity(fraction) {
    this.cutoff = fraction;
  }

  update(simTime, hidden, shape, streak, shade) {
    const { m, q, d, x, p, s, c } = this.tmp;
    const { points: pts, time } = shape;
    const pos = this.trail.geometry.attributes.position;
    const col = this.trail.geometry.attributes.color;
    this.tracks.forEach((tr, idx) => {
      const total = time[tr.start + tr.count - 1];
      const tau = (tr.phase + simTime) % PERIOD;
      let alpha = 0;
      if (tau <= total && tr.rank < this.cutoff && (hidden === 0 || tr.side !== hidden)) {
        const lo = pointAt(shape, tr.start, tr.count, tau, this.ring[0]);
        p.fromArray(this.ring[0]);
        d.set(pts[lo * 3 + 3] - pts[lo * 3], pts[lo * 3 + 4] - pts[lo * 3 + 1], pts[lo * 3 + 5] - pts[lo * 3 + 2]).normalize();
        q.setFromUnitVectors(x, d);
        const wake = Math.min(Math.max((this.wakeEnd - p.x) / WAKE_FADE, 0), 1);
        alpha = Math.min(tau / 0.6, (total - tau) / 0.6, 1) * ramp(shape.left[lo]) * wake * shape.presence[tr.line] * shade[lo];
        for (let i = 1; i <= TRAIL; i++) pointAt(shape, tr.start, tr.count, tau - (streak * i) / TRAIL, this.ring[i]);
      }
      m.compose(p, q, s.setScalar(alpha > 0.02 ? 1 : 0));
      this.heads.setMatrixAt(idx, m);
      this.heads.setColorAt(idx, c.setScalar(Math.max(alpha, 0) * 0.85));
      for (let i = 0; i < TRAIL; i++) {
        const v = (idx * TRAIL + i) * 2;
        pos.array.set(this.ring[i], v * 3);
        pos.array.set(this.ring[i + 1], v * 3 + 3);
        col.array.fill(Math.max(alpha, 0) * TRAIL_GLOW * (1 - i / TRAIL), v * 3, v * 3 + 3);
        col.array.fill(Math.max(alpha, 0) * TRAIL_GLOW * (1 - (i + 1) / TRAIL), v * 3 + 3, v * 3 + 6);
      }
    });
    this.heads.instanceMatrix.needsUpdate = true;
    this.heads.instanceColor.needsUpdate = true;
    pos.needsUpdate = true;
    col.needsUpdate = true;
  }
}
