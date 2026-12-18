import * as THREE from 'three';
import { isRound, pieces, symmetryAxle, wheelAxis } from './axle.js';

export function indexOf(g) {
  return g.index ? g.index.array : Uint32Array.from({ length: g.getAttribute('position').count }, (_, i) => i);
}

const WELD = 2e4; // per metre: corners closer than 0.05 mm are one corner
const SPOKED_CORNERS = 500; // smaller rim pieces are rings, nuts and bolts: their surface fit is exact
const SPOKE_MISS = 0.001; // m: a piece that lands this close on itself one spoke round is spoked, so its spokes set its axle

function piecesOf(part) {
  part.updateMatrix();
  const index = indexOf(part.geometry);
  const position = part.geometry.getAttribute('position');
  const v = new THREE.Vector3();
  const at = (i) => v.fromBufferAttribute(position, i).applyMatrix4(part.matrix).toArray();
  const keys = Array.from(index, (i) => [position.getX(i), position.getY(i), position.getZ(i)].map((c) => Math.round(c * WELD)).join());
  return pieces(keys).map((tris) => {
    const ids = tris.flatMap((t) => [index[3 * t], index[3 * t + 1], index[3 * t + 2]]);
    const corners = new Set(ids);
    const points = [...corners].flatMap(at);
    const mid = [0, 1, 2].map((k) => points.filter((_, j) => j % 3 === k).reduce((s, c) => s + c, 0) / corners.size);
    return { part, corners, coords: ids.flatMap(at), points, mid };
  });
}

function axleOf(piece) {
  const fit = wheelAxis(piece.coords);
  if (piece.part.userData.studio !== 'rim' || piece.corners.size < SPOKED_CORNERS) return fit;
  const spokes = symmetryAxle(piece.points, fit);
  return spokes.miss < SPOKE_MISS ? spokes : fit;
}

function uprightFix({ axis, centre }) {
  const upright = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(...axis), new THREE.Vector3(0, 1, 0));
  return new THREE.Matrix4().makeRotationFromQuaternion(upright).multiply(new THREE.Matrix4().makeTranslation(...centre.map((c) => -c)));
}

function movePiece({ part, corners }, fix, moved) {
  const toPart = part.matrix.clone().invert().multiply(fix).multiply(part.matrix);
  const turn = new THREE.Matrix3().getNormalMatrix(toPart);
  const position = part.geometry.getAttribute('position');
  const normal = part.geometry.getAttribute('normal');
  const done = moved.get(position) ?? new Set();
  const v = new THREE.Vector3();
  corners.forEach((i) => {
    if (done.has(i)) return;
    done.add(i);
    v.fromBufferAttribute(position, i).applyMatrix4(toPart);
    position.setXYZ(i, v.x, v.y, v.z);
    if (!normal) return;
    v.fromBufferAttribute(normal, i).applyMatrix3(turn).normalize();
    normal.setXYZ(i, v.x, v.y, v.z);
  });
  moved.set(position, done);
  position.needsUpdate = true;
  if (normal) normal.needsUpdate = true;
}

export function straighten(pivot) {
  const parts = pivot.children.filter((p) => p.isMesh);
  const rimFirst = [...parts].sort((a, b) => (b.userData.studio === 'rim') - (a.userData.studio === 'rim'));
  const found = rimFirst.flatMap(piecesOf); // a corner the rim shares with the tyre follows the rim, the part seen spinning
  const fitted = found.map((p) => ({ ...p, fix: isRound(p.coords) ? uprightFix(axleOf(p)) : null }));
  const round = fitted.filter((p) => p.fix);
  if (!round.length) return;
  const gap = (a, b) => Math.hypot(...a.map((c, i) => c - b[i]));
  const nearest = ({ part, mid }) => {
    const own = round.filter((r) => r.part === part);
    return (own.length ? own : round).reduce((a, b) => (gap(b.mid, mid) < gap(a.mid, mid) ? b : a));
  };
  const moved = new Map();
  fitted.forEach((p) => movePiece(p, p.fix ?? nearest(p).fix, moved));
}
