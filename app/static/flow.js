import * as THREE from 'three';
import { colourTable } from './flowdata.js';
import { unitHash } from './shape.js';

const RATE = 1.4;
const SPACING = 2.0;
const PERIOD = 20;
const ARROW_SHARE = 0.5;
const WAKE_FADE = 1.6;
const REF_SPEED = 200 / 3.6;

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
  group.userData = { material, position, colour };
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

export function simSeconds(realSeconds, inletMs) {
  return realSeconds * RATE * (inletMs / REF_SPEED);
}

export class Arrows {
  constructor(shape, carLength) {
    this.tracks = [];
    this.wakeEnd = carLength + WAKE_FADE;
    this.cutoff = 1;
    shape.keys.forEach((key, k) => {
      if (shape.counts[k] < 4 || unitHash(`${key}:arrows`) >= ARROW_SHARE) return;
      for (let j = 0; j < PERIOD / SPACING; j++) {
        this.tracks.push({ line: k, start: shape.starts[k], count: shape.counts[k], side: shape.side[k], rank: shape.rank[k], phase: unitHash(`${key}:${j}`) * PERIOD });
      }
    });
    const cone = new THREE.ConeGeometry(0.011, 0.07, 8).rotateZ(-Math.PI / 2);
    const mat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false });
    this.mesh = new THREE.InstancedMesh(cone, mat, this.tracks.length);
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.frustumCulled = false;
    this.mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(this.tracks.length * 3), 3);
    this.tmp = { m: new THREE.Matrix4(), q: new THREE.Quaternion(), d: new THREE.Vector3(), x: new THREE.Vector3(1, 0, 0), p: new THREE.Vector3(), s: new THREE.Vector3(1, 1, 1), c: new THREE.Color() };
  }

  setDensity(fraction) {
    this.cutoff = fraction;
  }

  update(simTime, hidden, shape) {
    const { m, q, d, x, p, s, c } = this.tmp;
    const { points: pts, time } = shape;
    this.tracks.forEach((tr, idx) => {
      const total = time[tr.start + tr.count - 1];
      const tau = (tr.phase + simTime) % PERIOD;
      let alpha = 0;
      if (tau <= total && tr.rank < this.cutoff && (hidden === 0 || tr.side !== hidden)) {
        let lo = tr.start;
        let hi = tr.start + tr.count - 1;
        while (hi - lo > 1) {
          const mid = (lo + hi) >> 1;
          if (time[mid] <= tau) lo = mid; else hi = mid;
        }
        const k = (tau - time[lo]) / Math.max(time[hi] - time[lo], 1e-6);
        const a = lo * 3;
        const b = hi * 3;
        p.set(pts[a] + (pts[b] - pts[a]) * k, pts[a + 1] + (pts[b + 1] - pts[a + 1]) * k, pts[a + 2] + (pts[b + 2] - pts[a + 2]) * k);
        d.set(pts[b] - pts[a], pts[b + 1] - pts[a + 1], pts[b + 2] - pts[a + 2]).normalize();
        q.setFromUnitVectors(x, d);
        const wake = Math.min(Math.max((this.wakeEnd - p.x) / WAKE_FADE, 0), 1);
        alpha = Math.min(tau / 0.6, (total - tau) / 0.6, 1) * wake * shape.presence[tr.line];
      }
      m.compose(p, q, s.setScalar(alpha > 0.02 ? 1 : 0));
      this.mesh.setMatrixAt(idx, m);
      this.mesh.setColorAt(idx, c.setScalar(Math.max(alpha, 0) * 0.85));
    });
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.instanceColor.needsUpdate = true;
  }
}
