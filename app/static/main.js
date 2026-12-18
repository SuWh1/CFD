import { Arrows, buildLines, cameraSide, hideSide, paintLines, setDensity, shadeLines } from './flow.js';
import { forceReadout, parseFlow, parseRange, velocityColour } from './flowdata.js';
import { readPrefs, savePrefs } from './prefs.js';
import { blendShapes, flowShape, sampleBlend } from './shape.js';
import { SHUTTER, spinWheels, travel } from './wheels.js';
import {
  applyLook, createStage, disposeCar, fitShadow, goTo, loadCar, okJson, poseWing, prepareCar, renderFrame, rollRoad, viewsFor,
} from './stage.js';

const $ = (sel) => document.querySelector(sel);
const WING_NAMES = { gt3rs: 'Stock', high: 'Steep', low: 'Shallow' };
const DIMMED = 0.2;
const TAIL_PAST_CAR = 4.5;
const REDUCED_MOTION = matchMedia('(prefers-reduced-motion: reduce)').matches;
const MORPH_MS = REDUCED_MOTION ? 0 : 1100;
const state = {
  ticket: 0, abort: null, car: null, carId: null, wing: 'gt3rs', want: { car: null, wing: 'gt3rs' }, speedKmh: 200, liftArea: 0, dragArea: 0, source: 'estimate',
  view: 'hero', lines: null, arrows: null, blend: null, live: null, morph: null, wingDeg: 0, showLines: true, showArrows: true, ghost: false, nearSide: true, look: 'original',
  density: 0.5, lineOpacity: 1, dim: 1, arrowSpeed: 1, range: [20, 100], recolourPending: false, wheels: [], eye: null,
};

function browserStorage() {
  try {
    return window.localStorage;
  } catch (err) {
    console.warn('Settings will not be kept after a reload: the browser blocks storage.', err);
    return { getItem: () => null, setItem: () => {} };
  }
}

const storage = browserStorage();

function currentPrefs() {
  const layers = Object.fromEntries([...document.querySelectorAll('[data-toggle]')].map((b) => [b.dataset.toggle, b.getAttribute('aria-pressed') === 'true']));
  const { want, speedKmh, view, look, density, lineOpacity, arrowSpeed, range } = state;
  return { car: want.car, wing: want.wing, speedKmh, view, look, density, lineOpacity, arrowSpeed, range, layers };
}

function remember() {
  if (state.want.car) savePrefs(storage, currentPrefs());
}

function setStatus(text, busy = false) {
  const el = $('#status');
  el.textContent = text;
  el.classList.toggle('busy', busy);
}

function paintSlider(input) {
  input.style.setProperty('--progress', `${((input.value - input.min) / (input.max - input.min)) * 100}%`);
}

function updateReadouts() {
  const u = state.speedKmh / 3.6;
  const force = forceReadout({ source: state.source, lift: state.liftArea, drag: state.dragArea }, u);
  $('#speed-out').textContent = `${state.speedKmh} km/h`;
  $('#inlet-kmh').textContent = String(state.speedKmh);
  $('#inlet-ms').textContent = u.toFixed(1);
  $('#force-label').textContent = force.label;
  $('#force-note').textContent = force.note;
  $('#downforce').textContent = (force.newtons / 1000).toFixed(2);
  $('#downforce-kg').textContent = `≈ ${Math.round(force.newtons / 9.81)}`;
  paintSlider($('#speed'));
}

function colourScale(meta) {
  return { stops: meta.stops, velocity: state.range };
}

function paintColourBar(meta) {
  const [lo, hi] = state.range;
  const stops = [...Array(11).keys()].map((i) => {
    const c = velocityColour(colourScale(meta), lo + ((hi - lo) * i) / 10).map((v) => Math.round(Math.pow(Math.min(v, 1), 1 / 2.2) * 255));
    return `rgb(${c.join(',')}) ${100 - i * 10}%`;
  });
  $('#bar').style.background = `linear-gradient(to bottom, ${stops.reverse().join(', ')})`;
  $('#ticks').replaceChildren(...[0, 1, 2, 3, 4, 5].map((i) => {
    const span = document.createElement('span');
    span.textContent = String(Math.round(lo + ((hi - lo) * i) / 5));
    return span;
  }));
}

function recolourSoon(meta) {
  if (state.recolourPending) return;
  state.recolourPending = true;
  requestAnimationFrame(() => {
    state.recolourPending = false;
    if (state.lines) paintLines(state.lines, state.live, colourScale(meta), state.speedKmh / 3.6);
  });
}

function dispose(obj) {
  if (!obj) return;
  obj.removeFromParent();
  obj.traverse((o) => {
    o.geometry?.dispose();
    o.material?.dispose();
    o.dispose?.();
  });
}

function applyLineOpacity() {
  if (state.lines) state.lines.userData.material.opacity = state.lineOpacity * state.dim;
}

function applyDensity() {
  if (state.lines) setDensity(state.lines, state.density);
  state.arrows?.setDensity(state.density);
}

async function fetchFlow(carId, wing, signal) {
  const res = await fetch(`/api/flow?car=${encodeURIComponent(carId)}&wing=${wing}`, { signal });
  if (!res.ok) throw new Error((await res.json()).error || `flow request failed (${res.status})`);
  return parseFlow(await res.arrayBuffer());
}

function stepMorph(meta, now) {
  const m = state.morph;
  const k = m.duration ? Math.min(Math.max((now - m.start) / m.duration, 0), 1) : 1;
  const e = k * k * (3 - 2 * k);
  sampleBlend(state.blend, e, state.live);
  paintLines(state.lines, state.live, colourScale(meta), state.speedKmh / 3.6);
  state.wingDeg = m.from.deg + (m.to.deg - m.from.deg) * e;
  poseWing(state.car, state.wingDeg);
  state.liftArea = m.from.lift + (m.to.lift - m.from.lift) * e;
  state.dragArea = m.from.drag + (m.to.drag - m.from.drag) * e;
  updateReadouts();
  if (k >= 1) state.morph = null;
}

function showFlow(stage, meta, flow, wing, morph) {
  const length = state.car.info.dims[0];
  const target = flowShape(flow, length + TAIL_PAST_CAR);
  const to = { deg: meta.variants[wing], lift: flow.header.lift_area, drag: flow.header.drag_area ?? 0 };
  const sameForce = state.source === flow.header.source;
  state.source = flow.header.source;
  state.blend = blendShapes(morph && state.live ? state.live : target, target);
  state.live = sampleBlend(state.blend, 0);
  state.morph = { start: performance.now(), duration: morph ? MORPH_MS : 0, from: morph ? { deg: state.wingDeg, lift: sameForce ? state.liftArea : to.lift, drag: sameForce ? state.dragArea : to.drag } : to, to };
  [state.lines, state.arrows?.mesh].forEach(dispose);
  state.lines = buildLines(state.live);
  state.arrows = new Arrows(state.live, length);
  state.lines.visible = state.showLines;
  state.arrows.mesh.visible = state.showArrows;
  applyDensity();
  stage.scene.add(state.lines, state.arrows.mesh);
  stepMorph(meta, state.morph.start);
}

function placeCar(stage, car) {
  if (state.car) disposeCar(state.car);
  state.car = car;
  state.carId = car.info.id;
  state.wheels = car.info.wheels;
  state.eye = null;
  stage.scene.add(car.holder);
  applyLook(stage, car, state.look, state.ghost);
  stage.views = viewsFor(car.info.dims[0]);
  fitShadow(stage, car.info.dims);
  goTo(stage, state.view);
  $('#car-name').textContent = car.info.name;
  $('#car-tag').textContent = car.info.tag;
  showCredit(car.info.credit);
  document.title = `Virtual Wind Tunnel · ${car.info.name}`;
}

function showCredit(credit) {
  $('.credit').hidden = !credit;
  if (!credit) return;
  $('#credit').textContent = `${credit.author} · ${credit.licence.replaceAll(' ', '\u00a0')}`;
  $('#credit').href = credit.url;
}

function pressOnly(group, value, key) {
  group.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset[key] === value)));
}

async function load(stage, meta, carId, wing) {
  const ticket = ++state.ticket;
  state.abort?.abort();
  const abort = new AbortController();
  state.abort = abort;
  const switching = carId !== state.carId;
  const carName = meta.cars.find((c) => c.id === carId)?.name ?? carId;
  if (switching) {
    state.dim = DIMMED;
    applyLineOpacity();
  }
  setStatus(switching ? `Loading the ${carName}…` : `Solving the air for the ${WING_NAMES[wing]} wing…`, true);
  $('.dock').setAttribute('aria-busy', 'true');
  const carReady = switching
    ? fetch(`/api/car?car=${encodeURIComponent(carId)}`, { signal: abort.signal }).then(okJson).then((info) => loadCar(info, abort.signal))
      .then(async (loaded) => { await prepareCar(stage, loaded); return loaded; })
    : Promise.resolve(null);
  let car = null;
  try {
    let flow;
    [car, flow] = await Promise.all([carReady, fetchFlow(carId, wing, abort.signal)]);
    if (ticket !== state.ticket) {
      if (car) disposeCar(car);
      return;
    }
    if (car) placeCar(stage, car);
    state.wing = wing;
    showFlow(stage, meta, flow, wing, !car);
    setStatus(`${WING_NAMES[wing]} wing · ${flow.header.counts.length} streamlines ${flow.header.source === 'cfd' ? 'from CFD' : 'solved'}`);
  } catch (err) {
    carReady.then((late) => late && late !== state.car && disposeCar(late), () => {});
    if (ticket !== state.ticket) return;
    state.want = { car: state.carId ?? meta.cars[0].id, wing: state.wing };
    setStatus(`Could not load: ${err.message}`);
    console.error(err);
  } finally {
    if (ticket === state.ticket) {
      state.dim = 1;
      applyLineOpacity();
      $('.dock').removeAttribute('aria-busy');
      pressOnly($('#car-menu'), state.carId, 'car');
      pressOnly($('#wings'), state.wing, 'wing');
    }
  }
}

function setMenuOpen(open) {
  $('#car-menu').hidden = !open;
  $('#car-button').setAttribute('aria-expanded', String(open));
}

function setSettingsOpen(open) {
  $('#settings').hidden = !open;
  $('#settings-button').setAttribute('aria-expanded', String(open));
}

function setClean(clean) {
  document.body.classList.toggle('clean', clean);
  $('#clean-button').setAttribute('aria-pressed', String(clean));
  $('#clean-button').title = clean ? 'Show controls (H)' : 'Hide controls (H)';
  if (clean) setMenuOpen(false);
}

function wireCarMenu(stage, meta) {
  $('#car-menu').replaceChildren(...meta.cars.map((c) => {
    const b = document.createElement('button');
    b.dataset.car = c.id;
    b.setAttribute('aria-pressed', 'false');
    const name = document.createElement('span');
    name.textContent = c.name;
    const tag = document.createElement('small');
    tag.textContent = c.tag;
    b.append(name, tag);
    return b;
  }));
  $('#car-button').addEventListener('click', () => setMenuOpen($('#car-menu').hidden));
  $('#car-menu').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    setMenuOpen(false);
    $('#car-button').focus();
    if (b.dataset.car === state.want.car) return;
    state.want = { ...state.want, car: b.dataset.car };
    pressOnly($('#car-menu'), state.want.car, 'car');
    load(stage, meta, state.want.car, state.want.wing);
  });
  document.addEventListener('click', (e) => {
    if (!e.target.closest('#car-menu, #car-button')) setMenuOpen(false);
  });
}

function wireDock(stage, meta) {
  $('#wings').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b || b.dataset.wing === state.want.wing) return;
    state.want = { ...state.want, wing: b.dataset.wing };
    pressOnly($('#wings'), state.want.wing, 'wing');
    load(stage, meta, state.want.car, state.want.wing);
  });
  $('#views').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    state.view = b.dataset.view;
    pressOnly($('#views'), state.view, 'view');
    goTo(stage, state.view);
  });
  $('#speed').addEventListener('input', (e) => {
    state.speedKmh = Number(e.target.value);
    updateReadouts();
    recolourSoon(meta);
  });
  $('#settings-button').addEventListener('click', () => setSettingsOpen($('#settings').hidden));
  $('#settings-close').addEventListener('click', () => setSettingsOpen(false));
  $('#clean-button').addEventListener('click', () => setClean(!document.body.classList.contains('clean')));
}

const TOGGLES = {
  lines: (stage, on) => { state.showLines = on; if (state.lines) state.lines.visible = on; },
  arrows: (stage, on) => { state.showArrows = on; if (state.arrows) state.arrows.mesh.visible = on; },
  ghost: (stage, on) => { state.ghost = on; state.eye = null; if (state.car) applyLook(stage, state.car, state.look, on); },
  nearside: (stage, on) => { state.nearSide = on; },
  readout: (stage, on) => { $('.readout').hidden = !on; },
  legend: (stage, on) => { $('.colorbar').hidden = !on; },
};

function wireSlider(id, apply, format) {
  const input = $(`#${id}`);
  const show = () => {
    apply(Number(input.value));
    $(`#${id}-out`).textContent = format(Number(input.value));
    paintSlider(input);
  };
  input.addEventListener('input', show);
  show();
}

function wireRange(meta) {
  const lo = $('#range-lo');
  const hi = $('#range-hi');
  [lo.value, hi.value] = state.range.map(String);
  const apply = () => {
    const range = parseRange(lo.value, hi.value);
    [lo, hi].forEach((el) => el.setAttribute('aria-invalid', String(!range)));
    $('#range-error').hidden = Boolean(range);
    if (!range) return;
    state.range = range;
    paintColourBar(meta);
    recolourSoon(meta);
  };
  [lo, hi].forEach((el) => el.addEventListener('input', apply));
  $('#range-reset').addEventListener('click', () => {
    [lo.value, hi.value] = meta.velocity.map(String);
    apply();
  });
}

function wireSettings(stage, meta) {
  document.querySelectorAll('[data-toggle]').forEach((b) => b.addEventListener('click', () => {
    const on = b.getAttribute('aria-pressed') !== 'true';
    b.setAttribute('aria-pressed', String(on));
    TOGGLES[b.dataset.toggle](stage, on);
  }));
  wireSlider('density', (v) => { state.density = v / 100; applyDensity(); }, (v) => `${v}%`);
  wireSlider('opacity', (v) => { state.lineOpacity = v / 100; applyLineOpacity(); }, (v) => `${v}%`);
  wireSlider('arrow-speed', (v) => { state.arrowSpeed = v; }, (v) => `${v.toFixed(2)}×`);
  wireRange(meta);
  $('#looks').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    state.look = b.dataset.look;
    pressOnly($('#looks'), state.look, 'look');
    if (state.car) applyLook(stage, state.car, state.look, state.ghost);
  });
}

function wireKeys() {
  document.addEventListener('keydown', (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === 'Escape') {
      setMenuOpen(false);
      setSettingsOpen(false);
      setClean(false);
      return;
    }
    if (e.target.matches('input:not([type="range"])')) return;
    if (e.key === 'h' || e.key === 'H') setClean(!document.body.classList.contains('clean'));
  });
}

function choicesFor(meta) {
  const values = (group, key) => [...document.querySelectorAll(`${group} button`)].map((b) => b.dataset[key]);
  return { cars: meta.cars.map((c) => c.id), wings: Object.keys(meta.variants), views: values('#views', 'view'), looks: values('#looks', 'look') };
}

function setSlider(id, value) {
  if (Number.isFinite(value)) $(`#${id}`).value = String(value);
}

function applyPrefs(stage, saved) {
  setSlider('speed', saved.speedKmh);
  setSlider('density', saved.density * 100);
  setSlider('opacity', saved.lineOpacity * 100);
  setSlider('arrow-speed', saved.arrowSpeed);
  state.speedKmh = Number($('#speed').value);
  state.view = saved.view ?? state.view;
  state.look = saved.look ?? state.look;
  pressOnly($('#views'), state.view, 'view');
  pressOnly($('#looks'), state.look, 'look');
  Object.entries(saved.layers ?? {}).forEach(([name, on]) => {
    document.querySelector(`[data-toggle="${name}"]`).setAttribute('aria-pressed', String(on));
    TOGGLES[name](stage, on);
  });
}

function moved(eye, last) {
  return !last || eye.some((v, i) => Math.abs(v - last[i]) > 1e-4);
}

async function main() {
  const stage = createStage($('#view'));
  let last = performance.now();
  let simTime = 0;
  let distance = 0;
  stage.renderer.setAnimationLoop((now) => {
    const dt = (now - last) / 1000;
    const airMs = REDUCED_MOTION ? 0 : (state.speedKmh / 3.6) * state.arrowSpeed;
    if (!REDUCED_MOTION) {
      const step = travel(state.speedKmh, dt);
      simTime += step * state.arrowSpeed;
      distance += step;
    }
    stage.settle(dt);
    last = now;
    stage.controls.update();
    const side = state.nearSide ? cameraSide(stage.camera) : 0;
    if (state.morph) stepMorph(meta, now);
    if (state.lines) hideSide(state.lines, side);
    const eye = stage.camera.position.toArray();
    if (state.lines && (state.lines.userData.painted || moved(eye, state.eye))) {
      shadeLines(state.lines, state.live, eye, state.ghost ? [] : state.wheels);
      state.eye = eye;
    }
    state.arrows?.update(simTime, side, state.live, airMs * SHUTTER, state.lines.userData.shade);
    if (state.car) spinWheels(state.car, REDUCED_MOTION ? 0 : state.speedKmh / 3.6, dt);
    rollRoad(stage, distance);
    renderFrame(stage, state.car);
  });
  let meta;
  try {
    meta = await fetch('/api/meta').then(okJson);
  } catch (err) {
    setStatus(`Could not reach the app server: ${err.message}`);
    console.error(err);
    return;
  }
  const saved = readPrefs(storage, choicesFor(meta));
  applyPrefs(stage, saved);
  state.range = saved.range ?? [...meta.velocity];
  paintColourBar(meta);
  updateReadouts();
  wireCarMenu(stage, meta);
  wireDock(stage, meta);
  wireSettings(stage, meta);
  wireKeys();
  state.want = { car: saved.car ?? meta.cars[0].id, wing: saved.wing ?? state.wing };
  pressOnly($('#wings'), state.want.wing, 'wing');
  ['input', 'click'].forEach((type) => document.addEventListener(type, remember));
  load(stage, meta, state.want.car, state.want.wing);
}

main();
