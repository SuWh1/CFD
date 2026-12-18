import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { FOV, fitFov, glide, viewOffset } from './framing.js';
import { BLUR, GHOSTS, SPINNING, beyondRim, rideAt, roadShift, wheelOf } from './wheels.js';
import { indexOf, straighten } from './straighten.js';
import { RIM_LAYERS, addSpin, renderRims } from './spin.js';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

const ENVIRONMENT = { original: 0.85, studio: 0.3 };
const GLASS_OPACITY = 0.35;
const MAX_TEXTURE = 2048;
const ROAD_TILE = 12;
const ROAD_WIDTH = 16;
const ROAD_LENGTH = 72;
const LANE = 3.6;
const DASH = 3;
const GHOST_ALPHA = 0.25;
const GHOST_ORDER = -0.5;
const GHOST_LAYER = 0.01;
const GHOST_STEP = 0.0005; // a fixed order per copy: their centres differ, so depth sorting would reshuffle them as the camera moves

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
  const road = addFloor(scene, renderer);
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
  const rims = RIM_LAYERS.map(() => new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType }));
  const stage = { renderer, scene, camera, controls, settle, road, rims, shadow: addShadow(scene), views: viewsFor(4.6) };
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
  const lights = [key, rim, fill, new THREE.AmbientLight(0xffffff, 0.04)];
  lights.forEach((light) => RIM_LAYERS.forEach((layer) => light.layers.enable(layer)));
  scene.add(...lights);
}

function canvasOf(size, draw) {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  draw(canvas.getContext('2d'), size);
  return canvas;
}

function drawAsphalt(g, size) {
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  g.fillStyle = '#0d0f12';
  g.fillRect(0, 0, size, size);
  for (let i = 0; i < 60000; i++) {
    g.fillStyle = rnd() > 0.5 ? `rgba(40, 44, 50, ${0.05 + 0.1 * rnd()})` : `rgba(0, 0, 0, ${0.15 + 0.25 * rnd()})`;
    g.fillRect(rnd() * size, rnd() * size, 18 + rnd() * 60, 1 + rnd());
  }
  const across = (y) => size / 2 + (y / ROAD_WIDTH) * size;
  const dash = (DASH / ROAD_TILE) * size;
  const paint = g.createLinearGradient(0, 0, dash, 0);
  [[0, 0], [0.25, 0.26], [0.75, 0.26], [1, 0]].forEach(([at, a]) => paint.addColorStop(at, `rgba(214, 219, 224, ${a})`));
  g.fillStyle = paint;
  [-LANE / 2, LANE / 2].forEach((y) => g.fillRect(0, across(y) - 4, dash, 8));
}

function drawFade(g, size) {
  const img = g.createImageData(size, size);
  const ease = (t) => Math.min(Math.max(t, 0), 1) ** 2 * (3 - 2 * Math.min(Math.max(t, 0), 1));
  for (let v = 0; v < size; v++) {
    for (let u = 0; u < size; u++) {
      const a = 255 * ease(Math.min(u, size - u) / (0.2 * size)) * ease(Math.min(v, size - v) / (0.18 * size));
      img.data.set([a, a, a, 255], 4 * (v * size + u));
    }
  }
  g.putImageData(img, 0, 0);
}

function addFloor(scene, renderer) {
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.MeshBasicMaterial({ color: 0x040506 }));
  floor.position.set(2.3, 0, -0.002);
  const asphalt = new THREE.CanvasTexture(canvasOf(1024, drawAsphalt));
  asphalt.colorSpace = THREE.SRGBColorSpace;
  asphalt.wrapS = THREE.RepeatWrapping;
  asphalt.repeat.set(ROAD_LENGTH / ROAD_TILE, 1);
  asphalt.anisotropy = renderer.capabilities.getMaxAnisotropy();
  const road = new THREE.Mesh(new THREE.PlaneGeometry(ROAD_LENGTH, ROAD_WIDTH), new THREE.MeshBasicMaterial({
    map: asphalt, alphaMap: new THREE.CanvasTexture(canvasOf(256, drawFade)), transparent: true, depthWrite: false,
  }));
  road.position.set(2.3, 0, -0.001);
  road.renderOrder = -2;
  scene.add(floor, road);
  return asphalt;
}

function addShadow(scene) {
  const blur = canvasOf(256, (g, size) => {
    const r = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    r.addColorStop(0, 'rgba(0, 0, 0, 0.96)');
    r.addColorStop(0.6, 'rgba(0, 0, 0, 0.75)');
    r.addColorStop(1, 'rgba(0, 0, 0, 0)');
    g.fillStyle = r;
    g.fillRect(0, 0, size, size);
  });
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({
    map: new THREE.CanvasTexture(blur), transparent: true, depthWrite: false,
  }));
  shadow.renderOrder = -1;
  shadow.visible = false;
  scene.add(shadow);
  return shadow;
}

export function fitShadow(stage, [length, width]) {
  stage.shadow.scale.set(length * 1.18, width * 1.3, 1);
  stage.shadow.position.set(length / 2, 0, 0.002);
  stage.shadow.visible = true;
}

export function rollRoad(stage, simTime) {
  stage.road.offset.x = roadShift(simTime, ROAD_TILE);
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


function sharing(g, ids) {
  const out = new THREE.BufferGeometry();
  Object.entries(g.attributes).forEach(([name, attr]) => out.setAttribute(name, attr));
  out.setIndex(ids);
  out.boundingSphere = g.boundingSphere;
  return out;
}

function detach(mesh, ids, pivot, studio) {
  const part = new THREE.Mesh(sharing(mesh.geometry, ids), mesh.material);
  part.userData = { ...mesh.userData, studio };
  mesh.parent.add(part);
  part.position.copy(mesh.position);
  part.quaternion.copy(mesh.quaternion);
  part.scale.copy(mesh.scale);
  part.updateMatrixWorld(true);
  pivot.attach(part);
  return part;
}

function splitWing(mesh, triangles, pivot) {
  const index = indexOf(mesh.geometry);
  const isWing = new Uint8Array(index.length / 3);
  triangles.forEach((t) => { isWing[t] = 1; });
  const body = [];
  const wing = [];
  for (let t = 0; t < isWing.length; t++) (isWing[t] ? wing : body).push(index[3 * t], index[3 * t + 1], index[3 * t + 2]);
  const part = detach(mesh, wing, pivot, 'wing');
  mesh.geometry = sharing(mesh.geometry, body);
  return part;
}

function moveVertices(mesh, place, ids) {
  mesh.geometry = mesh.geometry.clone();
  mesh.geometry.boundingBox = null;
  mesh.geometry.boundingSphere = null;
  const position = mesh.geometry.getAttribute('position');
  const inverse = mesh.matrixWorld.clone().invert();
  const v = new THREE.Vector3();
  (ids ?? Array.from({ length: position.count }, (_, i) => i)).forEach((i, k) => {
    v.fromBufferAttribute(position, i).applyMatrix4(mesh.matrixWorld);
    v.fromArray(place([v.x, v.y, v.z], k)).applyMatrix4(inverse);
    position.setXYZ(i, v.x, v.y, v.z);
  });
}

function fitRide(byKey, ride) {
  ride.parts.forEach(([mesh, prim]) => {
    const o = byKey.get(`${mesh}:${prim}`);
    if (o) moveVertices(o, (p) => rideAt(p, ride));
  });
  ride.nudges.forEach(([mesh, prim, ids, points]) => {
    const o = byKey.get(`${mesh}:${prim}`);
    if (o) moveVertices(o, (_, k) => points[k], ids);
  });
}

function splitWheels(mesh, wheels, pivots) {
  const index = indexOf(mesh.geometry);
  const position = mesh.geometry.getAttribute('position');
  const v = new THREE.Vector3();
  const groups = wheels.map(() => []);
  const tyres = wheels.map(() => []);
  const rest = [];
  for (let t = 0; t < index.length; t += 3) {
    const c = [0, 0, 0];
    for (let k = 0; k < 3; k++) {
      v.fromBufferAttribute(position, index[t + k]).applyMatrix4(mesh.matrixWorld);
      c[0] += v.x / 3;
      c[1] += v.y / 3;
      c[2] += v.z / 3;
    }
    const w = wheelOf(c, wheels);
    const into = w < 0 ? rest : mesh.userData.studio === 'rim' && beyondRim(c, wheels[w]) ? tyres[w] : groups[w];
    into.push(index[t], index[t + 1], index[t + 2]);
  }
  const parts = [
    ...groups.flatMap((ids, w) => (ids.length ? [detach(mesh, ids, pivots[w], mesh.userData.studio)] : [])),
    ...tyres.flatMap((ids, w) => (ids.length ? [detach(mesh, ids, pivots[w], 'tire')] : [])),
  ];
  if (parts.length) mesh.geometry = sharing(mesh.geometry, rest);
  return parts;
}

function addBlur(holder, wheel) {
  const blurs = Object.entries(BLUR).flatMap(([studio, { solid }], layer) => {
    const parts = wheel.pivot.children.filter((p) => p.userData.studio === studio);
    if (!parts.length) return [];
    const ghosts = Array.from({ length: GHOSTS }, (_, k) => {
      const ghost = new THREE.Group();
      ghost.userData.solid = solid && k === 0;
      ghost.position.copy(wheel.pivot.position);
      ghost.visible = false;
      parts.forEach((part) => {
        const copy = new THREE.Mesh(part.geometry);
        copy.position.copy(part.position);
        copy.quaternion.copy(part.quaternion);
        copy.scale.copy(part.scale);
        copy.renderOrder = GHOST_ORDER + layer * GHOST_LAYER + k * GHOST_STEP;
        copy.userData.source = part;
        ghost.add(copy);
      });
      holder.add(ghost);
      return ghost;
    });
    return [{ parts, ghosts }];
  });
  const rims = wheel.pivot.children.filter((p) => p.userData.studio === 'rim');
  return { ...wheel, blurs, spin: addSpin(holder, wheel.pivot, rims), blurred: false, angle: 0, arc: 0 };
}

function blurMaterials(car) {
  car.ghostMaterials.forEach((m) => m.dispose());
  car.ghostMaterials.clear();
  car.wheels.forEach((w) => w.blurs.forEach((b) => b.ghosts.forEach((ghost) => ghost.children.forEach((copy) => {
    const source = copy.userData.source.material;
    if (ghost.userData.solid) {
      copy.material = source;
      return;
    }
    if (!car.ghostMaterials.has(source)) {
      car.ghostMaterials.set(source, Object.assign(source.clone(), {
        transparent: true, opacity: source.opacity * GHOST_ALPHA, depthWrite: false,
        polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4,
      }));
    }
    copy.material = car.ghostMaterials.get(source);
  }))));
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
  const wheels = info.wheels.map((w) => {
    const hub = new THREE.Group();
    hub.position.set(w.x, (w.y0 + w.y1) / 2, w.z);
    holder.add(hub);
    return { pivot: hub };
  });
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
  if (info.ride) fitRide(byKey, info.ride);
  info.wing.triangles.forEach(([mesh, prim, tris]) => {
    const o = byKey.get(`${mesh}:${prim}`);
    if (o) meshes.push(splitWing(o, tris, pivot));
  });
  meshes.filter((o) => SPINNING.has(o.userData.studio)).forEach((o) => {
    meshes.push(...splitWheels(o, info.wheels, wheels.map((w) => w.pivot)));
  });
  wheels.forEach((w) => straighten(w.pivot));
  const car = {
    info, holder, meshes, pivot, wheels: wheels.map((w) => addBlur(holder, w)), ghostMaterials: new Map(),
    studio: studioMaterials(), look: 'original', ghost: false,
  };
  blurMaterials(car);
  return car;
}

function allMaterials(car) {
  return new Set(car.meshes.map((m) => m.material));
}

export function applyLook(stage, car, look, ghost) {
  car.look = look;
  car.ghost = ghost;
  car.wheels.forEach((w) => { if (w.spin) w.spin.material.depthWrite = !ghost; });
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
  blurMaterials(car);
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
  stage.renderer.setRenderTarget(stage.rims[0]);
  RIM_LAYERS.forEach((layer, i) => (i ? stage.camera.layers.enable(layer) : stage.camera.layers.set(layer)));
  await stage.renderer.compileAsync(car.holder, stage.camera, stage.scene);
  stage.camera.layers.set(0);
  stage.renderer.setRenderTarget(null);
}

export function renderFrame(stage, car) {
  if (car) renderRims(stage.renderer, stage.scene, stage.camera, stage.rims, car.wheels);
  stage.renderer.render(stage.scene, stage.camera);
}

export function disposeCar(car) {
  car.holder.removeFromParent();
  const materials = new Set([...car.meshes.map((m) => m.userData.original), ...Object.values(car.studio)]);
  const textures = texturesOf(materials);
  car.holder.traverse((o) => o.geometry?.dispose());
  materials.forEach((mat) => mat.dispose());
  car.ghostMaterials.forEach((mat) => mat.dispose());
  car.wheels.forEach((w) => w.spin?.material.dispose());
  textures.forEach((t) => {
    t.source?.data?.close?.();
    t.dispose();
  });
}

export async function okJson(res) {
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || `${res.url} answered ${res.status}`);
  return res.json();
}
