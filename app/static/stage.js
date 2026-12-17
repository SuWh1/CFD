import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { FOV, fitFov, glide, viewOffset } from './framing.js';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

const ENVIRONMENT = { original: 0.85, studio: 0.3 };
const GLASS_OPACITY = 0.35;
const MAX_TEXTURE = 2048;

export function viewsFor(length) {
  const cx = length / 2;
  const hx = length * 0.38;
  return {
    hero: { pos: [hx - 5.9, -4.4, 2.2], target: [hx + 0.1, 0, 0.45] },
    side: { pos: [cx, -9.5, 0.7], target: [cx, 0, 0.6] },
    top: { pos: [cx, -0.01, 11], target: [cx, 0, 0] },
    front: { pos: [-6.2, -1.6, 1.3], target: [cx * 0.35, 0, 0.5] },
    rear: { pos: [length + 6.4, 1.2, 1.9], target: [length - 0.2, 0, 0.6] },
  };
}

export function createStage(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.toneMapping = THREE.AgXToneMapping;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x050608);
  scene.fog = new THREE.Fog(0x050608, 14, 32);
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = ENVIRONMENT.original;
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.05, 200);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * 0.495;
  controls.minDistance = 2;
  controls.maxDistance = 25;
  controls.addEventListener('start', () => cancelAnimationFrame(moving));
  addLights(scene);
  addFloor(scene);
  const view = { w: 0, h: 0, at: [0, 0, 0, 0], to: [0, 0, 0, 0] };
  const place = () => {
    const [left, right, top, bottom] = view.at;
    const [fullW, fullH, x, y] = viewOffset(view.w, view.h, { left, right, top, bottom });
    camera.setViewOffset(fullW, fullH, x, y, view.w, view.h);
  };
  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    const sized = w !== view.w || h !== view.h;
    if (sized) {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.fov = fitFov(camera.aspect);
    }
    Object.assign(view, { w, h, to: freeArea(w, h) });
    if (sized || REDUCED_MOTION) view.at = view.to;
    place();
  };
  const settle = (dt) => {
    if (view.at.every((v, i) => v === view.to[i])) return;
    view.at = glide(view.at, view.to, dt);
    place();
  };
  window.addEventListener('resize', resize);
  const observer = new ResizeObserver(resize);
  document.querySelector('.panel')?.addEventListener('animationend', resize);
  ['.panel', '.dock', '.hud-top'].forEach((sel) => {
    const el = document.querySelector(sel);
    if (el) observer.observe(el);
  });
  resize();
  const stage = { renderer, scene, camera, controls, settle, views: viewsFor(4.6) };
  goTo(stage, 'hero', false);
  return stage;
}

const PHONE_WIDTH = 720;
const REDUCED_MOTION = matchMedia('(prefers-reduced-motion: reduce)').matches;

function shown(selector) {
  const rect = document.querySelector(selector)?.getBoundingClientRect();
  return rect?.width ? rect : null;
}

function freeArea(w, h) {
  const panel = shown('.panel');
  const dock = shown('.dock');
  const hud = shown('.hud-top');
  return [0, w, (w <= PHONE_WIDTH || panel) && hud ? hud.bottom : 0, Math.min(dock ? dock.top : h, panel ? panel.top : h)];
}

function addLights(scene) {
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(2, -1, 6);
  const rim = new THREE.DirectionalLight(0xdfe8ff, 1.2);
  rim.position.set(9, 2, 3);
  const fill = new THREE.DirectionalLight(0xffffff, 0.35);
  fill.position.set(-5, -4, 2);
  scene.add(key, rim, fill, new THREE.AmbientLight(0xffffff, 0.04));
}

function addFloor(scene) {
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.MeshBasicMaterial({ color: 0x040506 }));
  floor.position.set(2.3, 0, -0.001);
  const grid = new THREE.GridHelper(40, 80, 0x262c33, 0x14181c);
  grid.rotation.x = Math.PI / 2;
  grid.position.set(2.3, 0, 0.001);
  grid.material.transparent = true;
  grid.material.opacity = 0.7;
  scene.add(floor, grid);
}

let moving = 0;

export function goTo(stage, name, animate = true) {
  cancelAnimationFrame(moving);
  const { camera, controls } = stage;
  const view = stage.views[name];
  const toPos = new THREE.Vector3(...view.pos);
  const toTarget = new THREE.Vector3(...view.target);
  if (!animate) {
    camera.position.copy(toPos);
    controls.target.copy(toTarget);
    controls.update();
    return;
  }
  const fromPos = camera.position.clone();
  const fromTarget = controls.target.clone();
  const start = performance.now();
  const step = (now) => {
    const k = Math.min((now - start) / 900, 1);
    const e = 1 - Math.pow(1 - k, 3);
    camera.position.lerpVectors(fromPos, toPos, e);
    controls.target.lerpVectors(fromTarget, toTarget, e);
    if (k < 1) moving = requestAnimationFrame(step);
  };
  moving = requestAnimationFrame(step);
}

function studioMaterials() {
  const std = (color, roughness, metalness = 0) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
  return {
    paint: new THREE.MeshPhysicalMaterial({ color: 0x16181b, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.08 }),
    window: new THREE.MeshPhysicalMaterial({ color: 0x020203, roughness: 0.04, clearcoat: 1 }),
    tire: std(0x0a0a0b, 0.85),
    rim: std(0x1a1b1d, 0.3, 1),
    disc: std(0x4a4b4e, 0.45, 1),
    caliper: std(0x111214, 0.4),
    lens: std(0x0c0d0f, 0.1, 0.5),
    light: std(0x2a2b2e, 0.15, 1),
    chrome: std(0x101113, 0.25, 1),
    carbon: std(0x070708, 0.4),
    interior: std(0x050505, 0.8),
    wing: new THREE.MeshStandardMaterial({ color: 0xe0261c, emissive: 0x9a1208, emissiveIntensity: 0.7, roughness: 0.4 }),
  };
}

function tameGlass(material) {
  if (!material.transmission) return;
  material.transmission = 0;
  material.transparent = true;
  material.opacity = Math.min(material.opacity, GLASS_OPACITY);
  material.depthWrite = false;
}

function splitWing(mesh, triangles, pivot) {
  const g = mesh.geometry;
  const index = g.index ? g.index.array : Uint32Array.from({ length: g.getAttribute('position').count }, (_, i) => i);
  const isWing = new Uint8Array(index.length / 3);
  triangles.forEach((t) => { isWing[t] = 1; });
  const body = [];
  const wing = [];
  for (let t = 0; t < isWing.length; t++) (isWing[t] ? wing : body).push(index[3 * t], index[3 * t + 1], index[3 * t + 2]);
  const share = (ids) => {
    const out = new THREE.BufferGeometry();
    Object.entries(g.attributes).forEach(([name, attr]) => out.setAttribute(name, attr));
    out.setIndex(ids);
    out.boundingSphere = g.boundingSphere;
    return out;
  };
  mesh.geometry = share(body);
  const part = new THREE.Mesh(share(wing), mesh.material);
  part.userData = { ...mesh.userData, studio: 'wing' };
  mesh.parent.add(part);
  part.position.copy(mesh.position);
  part.quaternion.copy(mesh.quaternion);
  part.scale.copy(mesh.scale);
  part.updateMatrixWorld(true);
  pivot.attach(part);
  return part;
}

export async function loadCar(info, signal) {
  const res = await fetch(`/api/model?car=${encodeURIComponent(info.id)}`, { signal });
  if (!res.ok) throw new Error(`the ${info.name} model answered ${res.status}`);
  const gltf = await new GLTFLoader().parseAsync(await res.arrayBuffer(), '');
  const model = new THREE.Group();
  model.matrixAutoUpdate = false;
  model.matrix.set(...info.matrix);
  model.add(gltf.scene);
  const pivot = new THREE.Group();
  pivot.position.set(info.wing.pivot[0], 0, info.wing.pivot[1]);
  const holder = new THREE.Group();
  holder.add(model, pivot);
  holder.updateMatrixWorld(true);
  const studio = new Map(info.studio.map(([mesh, prim, name]) => [`${mesh}:${prim}`, name]));
  const byKey = new Map();
  const meshes = [];
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const a = gltf.parser.associations.get(o);
    const key = a && a.meshes !== undefined ? `${a.meshes}:${a.primitives ?? 0}` : null;
    tameGlass(o.material);
    o.userData = { original: o.material, studio: (key && studio.get(key)) || 'carbon' };
    if (key) byKey.set(key, o);
    meshes.push(o);
  });
  info.wing.triangles.forEach(([mesh, prim, tris]) => {
    const o = byKey.get(`${mesh}:${prim}`);
    if (o) meshes.push(splitWing(o, tris, pivot));
  });
  return { info, holder, meshes, pivot, studio: studioMaterials(), look: 'original', ghost: false };
}

function allMaterials(car) {
  return new Set(car.meshes.map((m) => m.material));
}

export function applyLook(stage, car, look, ghost) {
  car.look = look;
  car.ghost = ghost;
  stage.scene.environmentIntensity = ENVIRONMENT[look];
  car.meshes.forEach((m) => {
    m.material = look === 'studio' ? car.studio[m.userData.studio] || car.studio.carbon : m.userData.original;
  });
  allMaterials(car).forEach((mat) => {
    mat.userData.base ??= { transparent: mat.transparent, opacity: mat.opacity, depthWrite: mat.depthWrite };
    const base = mat.userData.base;
    const see = ghost && mat !== car.studio.wing;
    mat.transparent = see || base.transparent;
    mat.opacity = see ? Math.min(base.opacity, 0.2) : base.opacity;
    mat.depthWrite = see ? false : base.depthWrite;
    mat.needsUpdate = true;
  });
}

export function poseWing(car, deltaDeg) {
  car.pivot.rotation.y = -THREE.MathUtils.degToRad(deltaDeg);
}

function texturesOf(materials) {
  const textures = new Set();
  materials.forEach((mat) => Object.values(mat).forEach((v) => { if (v?.isTexture) textures.add(v); }));
  return textures;
}

const nextFrame = () => new Promise(requestAnimationFrame);

async function shrinkSources(textures) {
  for (const source of new Set([...textures].map((t) => t.source))) {
    const img = source.data;
    const size = Math.max(img?.width ?? 0, img?.height ?? 0);
    if (size <= MAX_TEXTURE || !(img instanceof ImageBitmap)) continue;
    const k = MAX_TEXTURE / size;
    source.data = await createImageBitmap(img, {
      resizeWidth: Math.round(img.width * k), resizeHeight: Math.round(img.height * k), resizeQuality: 'high',
      premultiplyAlpha: 'none', colorSpaceConversion: 'none',
    });
    source.needsUpdate = true;
    img.close();
    await nextFrame();
  }
}

export async function prepareCar(stage, car) {
  const textures = texturesOf(new Set(car.meshes.map((m) => m.userData.original)));
  await shrinkSources(textures);
  for (const t of textures) {
    stage.renderer.initTexture(t);
    await nextFrame();
  }
  await stage.renderer.compileAsync(car.holder, stage.camera, stage.scene);
}

export function disposeCar(car) {
  car.holder.removeFromParent();
  const materials = new Set([...car.meshes.map((m) => m.userData.original), ...Object.values(car.studio)]);
  const textures = texturesOf(materials);
  car.holder.traverse((o) => o.geometry?.dispose());
  materials.forEach((mat) => mat.dispose());
  textures.forEach((t) => {
    t.source?.data?.close?.();
    t.dispose();
  });
}

export async function okJson(res) {
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || `${res.url} answered ${res.status}`);
  return res.json();
}
