import * as THREE from 'three';
import { FULL_TURN, posesFor } from './wheels.js';

export const RIM_LAYERS = [1, 2]; // one per side of the car: a far rim seen through a near one must not land in its smear
const SPIN_ORDER = -0.2; // after the tyre and disc blur copies, before the flow lines its depth hides
const MAX_STEPS = 64;
const STEP_ARC = 0.01; // rad between the samples that fill the gap between two drawn rim angles
const STILL = 0;

const VERTEX = `
varying vec3 vWorld;
void main() {
  vec4 world = modelMatrix * vec4(position, 1.0);
  vWorld = world.xyz;
  gl_Position = projectionMatrix * viewMatrix * world;
}`;

const FRAGMENT = `
uniform sampler2D rims;
uniform float opacity;
uniform float spacing;
uniform int steps;
uniform mat4 viewProjection;
uniform vec3 centre;
uniform vec3 axis;
varying vec3 vWorld;
void main() {
  vec3 r = vWorld - centre;
  vec3 hub = centre + axis * dot(r, axis);
  vec3 u = r - axis * dot(r, axis);
  vec3 w = cross(axis, u);
  float jitter = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
  vec4 sum = vec4(0.0);
  float weights = 0.0;
  for (int i = 0; i < MAX_STEPS; i++) {
    if (i >= steps) break;
    float t = 2.0 * (float(i) + jitter) / float(steps) - 1.0;
    float a = spacing * t;
    float weight = 1.0 - abs(t);
    vec4 clip = viewProjection * vec4(hub + u * cos(a) + w * sin(a), 1.0);
    sum += weight * texture2D(rims, clip.xy / clip.w * 0.5 + 0.5);
    weights += weight;
  }
  sum /= max(weights, 1e-4);
  gl_FragColor = vec4(sum.rgb / max(sum.a, 1e-4) * opacity, sum.a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const DEPTH_ONLY = { colorWrite: false, depthWrite: true, depthFunc: THREE.LessEqualDepth, blending: THREE.NoBlending };
const ADD_WEIGHTED = {
  colorWrite: true,
  depthWrite: false,
  depthFunc: THREE.EqualDepth,
  blending: THREE.CustomBlending,
  blendSrc: THREE.ConstantAlphaFactor,
  blendDst: THREE.OneFactor,
};
const SAVED = [...new Set([...Object.keys(DEPTH_ONLY), ...Object.keys(ADD_WEIGHTED), 'blendAlpha'])];

function shapeOf(parts) {
  const v = new THREE.Vector3();
  let reach = 0;
  let lo = Infinity;
  let hi = -Infinity;
  parts.forEach((part) => {
    part.updateMatrix();
    const position = part.geometry.getAttribute('position');
    const index = part.geometry.index?.array ?? Array.from({ length: position.count }, (_, i) => i);
    index.forEach((i) => {
      v.fromBufferAttribute(position, i).applyMatrix4(part.matrix);
      reach = Math.max(reach, Math.hypot(v.x, v.z));
      lo = Math.min(lo, v.y);
      hi = Math.max(hi, v.y);
    });
  });
  return { reach, lo, hi };
}

export function addSpin(holder, pivot, rims) {
  if (!rims.length) return null;
  const side = pivot.position.y < 0 ? 0 : 1;
  rims.forEach((part) => part.layers.set(RIM_LAYERS[side]));
  const { reach, lo, hi } = shapeOf(rims);
  const spin = new THREE.Mesh(new THREE.CylinderGeometry(reach, reach, hi - lo, 64), new THREE.ShaderMaterial({
    uniforms: {
      rims: { value: null },
      opacity: { value: 1 },
      spacing: { value: 0 },
      steps: { value: 1 },
      viewProjection: { value: new THREE.Matrix4() },
      centre: { value: new THREE.Vector3() },
      axis: { value: new THREE.Vector3(0, 1, 0) },
    },
    defines: { MAX_STEPS },
    vertexShader: VERTEX,
    fragmentShader: FRAGMENT,
    transparent: true,
  }));
  spin.position.copy(pivot.position);
  spin.position.y += (lo + hi) / 2;
  spin.renderOrder = SPIN_ORDER;
  spin.userData.rims = rims;
  spin.userData.side = side;
  holder.add(spin);
  return spin;
}

const clearColour = new THREE.Color();
const size = new THREE.Vector2();

function drawPoses(renderer, scene, camera, wheels) {
  const materials = [...new Set(wheels.flatMap((w) => w.spin.userData.rims.map((part) => part.material)))];
  const saved = materials.map((m) => Object.fromEntries(SAVED.map((key) => [key, m[key]])));
  const { spacing, poses } = posesFor(wheels[0].angle, wheels[0].arc);
  try {
    poses.forEach(({ at, weight }) => {
      wheels.forEach((w) => { w.pivot.rotation.y = at % FULL_TURN; });
      renderer.clearDepth();
      materials.forEach((m) => Object.assign(m, DEPTH_ONLY));
      renderer.render(scene, camera);
      materials.forEach((m) => Object.assign(m, ADD_WEIGHTED, { blendAlpha: weight }));
      renderer.render(scene, camera);
    });
  } finally {
    materials.forEach((m, i) => Object.assign(m, saved[i]));
    wheels.forEach((w) => { w.pivot.rotation.y = STILL; });
  }
  return spacing;
}

function accumulate(renderer, scene, camera, target, layer, wheels) {
  renderer.setRenderTarget(target);
  renderer.clear();
  camera.layers.set(layer);
  const spacing = drawPoses(renderer, scene, camera, wheels);
  wheels.forEach((w) => {
    const u = w.spin.material.uniforms;
    const { material } = w.spin.userData.rims[0];
    u.rims.value = target.texture;
    u.opacity.value = material.transparent ? material.opacity : 1; // shortcut: one opacity per rim, true for every look here; premultiply in the pose pass if a rim mixes see-through parts
    u.spacing.value = spacing;
    u.steps.value = Math.min(MAX_STEPS, Math.max(2, Math.ceil((2 * spacing) / STEP_ARC)));
  });
}

export function renderRims(renderer, scene, camera, targets, wheels) {
  const spinning = wheels.filter((w) => w.spin);
  spinning.forEach((w) => {
    w.spin.visible = w.blurred;
    w.spin.userData.rims.forEach((part) => part.layers.set(w.blurred ? RIM_LAYERS[w.spin.userData.side] : 0));
  });
  const blurred = spinning.filter((w) => w.blurred);
  if (!blurred.length) return;
  renderer.getDrawingBufferSize(size);
  targets.forEach((t) => { if (t.width !== size.x || t.height !== size.y) t.setSize(size.x, size.y); });
  const background = scene.background;
  const clearAlpha = renderer.getClearAlpha();
  const autoClear = renderer.autoClear;
  const layers = camera.layers.mask;
  renderer.getClearColor(clearColour);
  scene.background = null;
  renderer.autoClear = false;
  renderer.setClearColor(0x000000, 0);
  try {
    RIM_LAYERS.forEach((layer, side) => {
      const own = blurred.filter((w) => w.spin.userData.side === side);
      if (own.length) accumulate(renderer, scene, camera, targets[side], layer, own);
    });
  } finally {
    camera.layers.mask = layers;
    renderer.setRenderTarget(null);
    renderer.autoClear = autoClear;
    renderer.setClearColor(clearColour, clearAlpha);
    scene.background = background;
  }
  blurred.forEach((w) => {
    const u = w.spin.material.uniforms;
    u.viewProjection.value.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    w.pivot.getWorldPosition(u.centre.value);
    u.axis.value.setFromMatrixColumn(w.pivot.matrixWorld, 1).normalize();
  });
}
