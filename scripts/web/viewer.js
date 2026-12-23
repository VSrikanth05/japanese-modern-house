import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const SCENE = __SCENE__, COL = __COLLISION__, LIGHTMAP = __LIGHTMAP__;
const $ = s => document.querySelector(s), body = document.body, query = new URLSearchParams(location.search);
// Blender (x,y,z-up) -> three (x, z, -y)
const V = p => new THREE.Vector3(p[0], p[2], -p[1]);

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.AgXToneMapping; renderer.toneMappingExposure = +(query.get('exp') || 1.5);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.shadowMap.autoUpdate = false;
let ratio = Math.min(devicePixelRatio, 1.5); renderer.setPixelRatio(ratio);
body.prepend(renderer.domElement);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(68, 1, .05, 260);
camera.rotation.order = 'YXZ';

// ---- golden-hour sun: the only realtime light, with a single static shadow map
const sunDir = V(SCENE.sun_dir).normalize(), sun = new THREE.DirectionalLight(new THREE.Color(...SCENE.sun_color), SCENE.sun_energy);
sun.target.position.set(12.2, 0, -5.2); sun.position.copy(sun.target.position).addScaledVector(sunDir, 40);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -.0004; sun.shadow.normalBias = .018;
Object.assign(sun.shadow.camera, { left: -18.5, right: 18.5, top: 10.5, bottom: -9.5, near: 6, far: 78 });
scene.add(sun, sun.target);

// ---- sky dome
const sky = new THREE.Mesh(new THREE.SphereGeometry(200, 48, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { s: { value: sunDir } },
  vertexShader: 'varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec3 d;uniform vec3 s;void main(){vec3 n=normalize(d);float h=max(n.y,0.);float c=max(dot(n,s),0.);
    vec3 col=mix(vec3(.92,.74,.55),vec3(.40,.55,.72),smoothstep(0.,.42,h));col=mix(col,vec3(.20,.33,.54),smoothstep(.35,1.,h));
    col+=vec3(1.,.62,.30)*(pow(c,6.)*.30+pow(c,60.)*.7)+vec3(1.,.8,.55)*pow(c,1400.)*14.;gl_FragColor=vec4(col*.95,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }` }));
sky.position.set(7, 0, -8); scene.add(sky);

// ---- baked light: UV1 lightmap or per-vertex irradiance, both sqrt(L/scale); env maps contribute reflections only
const lmTex = new THREE.TextureLoader().load(LIGHTMAP); lmTex.flipY = false; lmTex.channel = 1; lmTex.generateMipmaps = false; lmTex.minFilter = THREE.LinearFilter;
const clock = { value: 0 }, SC = SCENE.scale.toFixed(3);
function baked(mat, kind) {
  mat.onBeforeCompile = sh => {
    if (kind === 'lm') sh.uniforms.uLM = { value: lmTex };
    sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>\n${kind === 'lm' ? '#ifndef USE_UV1\nattribute vec2 uv1;\n#endif\nvarying vec2 vLM;' : 'attribute vec3 _irrad;varying vec3 vIrr;'}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>\n${kind === 'lm' ? 'vLM=uv1;' : 'vIrr=_irrad;'}`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>\n${kind === 'lm' ? 'uniform sampler2D uLM;varying vec2 vLM;' : 'varying vec3 vIrr;'}`)
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularF90=mix(1.,.12,smoothstep(.12,.5,material.roughness));')   // rough ground must not glare toward the low sun
      .replace('#include <lights_fragment_maps>', `vec3 bk=${kind === 'lm' ? 'texture2D(uLM,vLM).rgb' : 'vIrr'};bk=bk*bk*${SC};irradiance+=bk*PI;
        #if defined(USE_ENVMAP) && defined(RE_IndirectSpecular)
          float occ=clamp(dot(bk,vec3(.333))*3.2,.04,1.);
          radiance+=getIBLRadiance(geometryViewDir,geometryNormal,material.roughness)*occ;
        #endif`);
    if (query.get('show') === 'light') sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>', '#include <opaque_fragment>\ngl_FragColor=vec4(bk,1.);');
  };
  mat.customProgramCacheKey = () => 'baked-' + kind;
}

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const bar = $('#bar i'), status = $('#status');
if (location.protocol === 'file:') fail('Browsers block 3D files opened straight from disk. Start the local server from the README, then open http://localhost:8123/walkthrough.html');
else loader.load('japanese_modern_house_walkable.glb', onLoad, e => { if (e.total) bar.style.width = 100 * e.loaded / e.total + '%'; }, e => { console.error(e); fail('The house file could not be loaded. Keep japanese_modern_house_walkable.glb next to this page and reload.'); });
function fail(t) { status.textContent = t; $('#bar').hidden = true; }

let pool = null;
// flames sway more toward their tips; base sits at the fire pit floor
function flicker(m) {
  m.onBeforeCompile = sh => { sh.uniforms.uT = clock; sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uT;').replace('#include <begin_vertex>', `#include <begin_vertex>
    float fh=max(position.y+.30,0.);transformed.x+=fh*fh*.28*sin(uT*7.+position.x*9.+fh*6.);transformed.z+=fh*fh*.24*sin(uT*5.3+position.z*11.+fh*5.);transformed.y+=fh*.16*sin(uT*9.+position.x*23.+position.z*17.);`); };
  m.customProgramCacheKey = () => 'flame';
}
const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
function onLoad(g) {
  const done = new Map();
  g.scene.traverse(o => {
    if (!o.isMesh) return;
    const a = o.geometry.attributes, kind = a.uv1 ? 'lm' : a._irrad ? 'vx' : 'none', key = o.material.uuid + kind;
    if (!done.has(key)) {
      const m = done.size && [...done.values()].some(x => x.src === o.material) ? o.material.clone() : o.material; m.userData.kind = kind;
      for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) t.anisotropy = aniso;
      if (kind !== 'none') baked(m, kind);
      if (m.transparent) m.depthWrite = false;
      if (m.name === 'glass') m.envMapIntensity = .7;
      if (m.name === 'stone_dark') { m.roughnessMap = null; m.roughness = .9; }   // honed slabs would flare white against the low sun
      if (m.name === 'pool_water') { pool = m; m.normalScale.set(.25, .25); m.envMapIntensity = 1.6; }
      if (m.name.startsWith('glow_flame')) { m.color.set(0); m.emissive.set(m.name.endsWith('core') ? 0xffc43a : 0xff8c12); m.emissiveIntensity = m.name.endsWith('core') ? 1.5 : 1.0; m.envMapIntensity = 0; flicker(m); }
      done.set(key, { src: o.material, m });
    }
    o.material = done.get(key).m;
    const n = o.material.name;
    o.receiveShadow = kind !== 'none'; o.castShadow = !['glass', 'glass_frosted', 'water', 'hills', 'mirror'].includes(n) && !n.startsWith('glow');
    o.matrixAutoUpdate = false; o.updateMatrix();
  });
  scene.add(g.scene); scene.updateMatrixWorld(true);
  renderer.shadowMap.needsUpdate = true;
  // reflections captured from inside the house itself
  const pm = new THREE.PMREMGenerator(renderer), rt = new THREE.WebGLCubeRenderTarget(256, { type: THREE.HalfFloatType, generateMipmaps: true }), cc = new THREE.CubeCamera(.1, 250, rt);
  cc.position.copy(V([7.2, 4.2, 1.5])); const tm = renderer.toneMapping; renderer.toneMapping = THREE.NoToneMapping; cc.update(renderer, scene); renderer.toneMapping = tm;
  scene.environment = pm.fromCubemap(rt.texture).texture; pm.dispose();
  // true planar look for the bath mirror: a local probe from the vanity
  const rt2 = new THREE.WebGLCubeRenderTarget(512, { type: THREE.HalfFloatType, generateMipmaps: true }); cc.renderTarget = rt2; const c2 = new THREE.CubeCamera(.1, 250, rt2);
  c2.position.copy(V([13.3, 7.1, 1.6])); renderer.toneMapping = THREE.NoToneMapping; c2.update(renderer, scene); renderer.toneMapping = tm;
  for (const { m } of done.values()) if (m.name === 'mirror') { m.envMap = new THREE.PMREMGenerator(renderer).fromCubemap(rt2.texture).texture; m.envMapIntensity = 1; m.needsUpdate = true; }
  renderer.compile(scene, camera);
  bar.style.width = '100%'; status.textContent = touch ? 'Tap anywhere to walk in' : 'Click anywhere to walk in'; body.classList.add('ready');
  window.__ready = true;
}

// ---- movement: circle body vs. the collision boxes exported from Blender, smooth floor following
const boxes = Object.values(COL).flatMap(k => k.boxes), floors = Object.values(COL).flatMap(k => k.floors);
const R = .25, STEP = .36, EYE = 1.62, LIM = [-4.3, -11.3, 28.7, 20.7];
const floorAt = (x, y) => { let z = -99; for (const f of floors) if (x >= f[0] && x <= f[2] && y >= f[1] && y <= f[3] && f[4] > z) z = f[4]; return z; };
const P = { x: 2.75, y: 1.35, z: -.15, eye: 1.5, yaw: 0, pitch: 0, vx: 0, vy: 0 };
function push(x, y, f) {
  for (let it = 0; it < 3; it++) for (const b of boxes) {
    if (b[4] >= f + 1.75 || b[5] <= f + STEP) continue;
    const cx = Math.max(b[0], Math.min(x, b[2])), cy = Math.max(b[1], Math.min(y, b[3])), dx = x - cx, dy = y - cy, d2 = dx * dx + dy * dy;
    if (d2 >= R * R) continue;
    if (d2 > 1e-10) { const d = Math.sqrt(d2), k = (R - d) / d; x += dx * k; y += dy * k; }
    else { const s = [[x - b[0], -1, 0], [b[2] - x, 1, 0], [y - b[1], 0, -1], [b[3] - y, 0, 1]].sort((p, q) => p[0] - q[0])[0]; x += s[1] * (s[0] + R); y += s[2] * (s[0] + R); }
  }
  return [Math.max(LIM[0], Math.min(LIM[2], x)), Math.max(LIM[1], Math.min(LIM[3], y))];
}
function move(dx, dy) {
  const n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / .08));
  for (let i = 0; i < n; i++) {
    for (const [ax, ay] of [[dx / n, 0], [0, dy / n]]) {
      const [x, y] = push(P.x + ax, P.y + ay, P.z), f = floorAt(x, y);
      if (f > -90 && f - P.z <= STEP) { P.x = x; P.y = y; P.z = f; }
    }
  }
}
const look = (from, to) => { const a = V(from), b = V(to), d = b.sub(a).normalize(); return [Math.atan2(-d.x, -d.z), Math.asin(d.y)]; };
const ROOMS = [['Genkan', [2.75, 1.35], [6.75, 6.7, 1.25]], ['Living', [4.0, 1.9], [8.3, 7.0, 1.0]], ['Tatami', [11.15, 4.0], [12.7, 1.6, .75]], ['Bedroom', [5.0, 7.75], [.6, 8.1, .9]], ['Hinoki Bath', [11.2, 6.1], [12.7, 9.7, .9]], ['Zen Garden', [6.0, 13.1], [8.6, 9.4, 1.1]], ['Gate', [1.4, -10.9], [3.4, 0, 1.2]], ['Pool', [18.6, -2.9], [23.6, 4.0, -.2]], ['Campfire', [19.9, 9.0], [22.6, 13.2, .1]]];
const nav = $('nav');
ROOMS.forEach(([n], i) => { const b = document.createElement('button'); b.innerHTML = `<small>${i + 1}</small>${n}`; b.onclick = e => { e.stopPropagation(); go(i); if (!touch) lock(); }; nav.append(b); });
function go(i) {
  const [, p, t] = ROOMS[i]; [P.x, P.y] = p; P.z = floorAt(...p); P.eye = P.z + EYE; P.vx = P.vy = 0;
  [P.yaw, P.pitch] = look([...p, P.eye], t); mark(i);
}
let marked = -2;
function mark(i) { if (i === marked) return; marked = i; [...nav.children].forEach((b, k) => b.classList.toggle('on', k === i)); const b = nav.children[i]; if (b && nav.scrollWidth > nav.clientWidth) nav.scrollTo({ left: b.offsetLeft - (nav.clientWidth - b.offsetWidth) / 2, behavior: 'smooth' }); }
const TAG = { genkan: 0, living: 1, tatami: 2, bedroom: 3, bath: 4, garden: 5, engawa: 5 };
function where() { let best = null; for (const f of floors) if (P.x >= f[0] && P.x <= f[2] && P.y >= f[1] && P.y <= f[3] && (!best || f[4] > best[4])) best = f; if (!best) return -1; if (Math.hypot(P.x - 21.9, P.y - 11.9) < 3.6) return 8; if (P.y < -6.5 && Math.abs(P.x - 1.4) < 4) return 6; return best[5] === 'pool' ? 7 : TAG[best[5]] ?? -1; }

const keys = new Set(), touch = matchMedia('(pointer:coarse)').matches, el = renderer.domElement;
const lock = () => { body.classList.add('walking'); $('#intro').classList.add('hide'); if (touch) return; try { const p = el.requestPointerLock?.(); p?.catch?.(() => {}); } catch {} };
$('#intro').onclick = () => { if (body.classList.contains('ready')) lock(); };
el.addEventListener('click', () => { if (body.classList.contains('ready') && !dragged) lock(); });
document.addEventListener('pointerlockchange', () => { const on = document.pointerLockElement === el; body.classList.toggle('walking', on); body.classList.toggle('paused', !on); if (!on) keys.clear(); });
const turn = (dx, dy, k = .0021) => { P.yaw -= dx * k; P.pitch = Math.max(-1.45, Math.min(1.45, P.pitch - dy * k)); };
document.addEventListener('mousemove', e => { if (document.pointerLockElement === el) turn(e.movementX, e.movementY); });
// fallback when pointer lock is unavailable: drag to look; on touch, left half walks and right half looks
let dragged = false; const ptr = new Map(), stick = { x: 0, y: 0 };
el.addEventListener('pointerdown', e => { ptr.set(e.pointerId, { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, walk: touch && e.clientX < innerWidth / 2 }); dragged = false; });
addEventListener('pointermove', e => { const p = ptr.get(e.pointerId); if (!p || document.pointerLockElement) return; if (Math.hypot(e.clientX - p.sx, e.clientY - p.sy) > 5) dragged = true;
  if (p.walk) { stick.x = Math.max(-1, Math.min(1, (e.clientX - p.sx) / 60)); stick.y = Math.max(-1, Math.min(1, (e.clientY - p.sy) / 60)); } else turn(e.clientX - p.x, e.clientY - p.y, -.0032); p.x = e.clientX; p.y = e.clientY; });
for (const t of ['pointerup', 'pointercancel']) addEventListener(t, e => { if (ptr.get(e.pointerId)?.walk) stick.x = stick.y = 0; ptr.delete(e.pointerId); });
addEventListener('keydown', e => { if (e.ctrlKey || e.metaKey) return; if (/^Digit[1-9]$/.test(e.code) && body.classList.contains('ready')) return go(+e.code[5] - 1); keys.add(e.code); if (/^(Arrow|Space)/.test(e.code)) e.preventDefault(); });
addEventListener('keyup', e => keys.delete(e.code)); addEventListener('blur', () => keys.clear());

function resize() { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.fov = camera.aspect < 1 ? 82 : 68; camera.updateProjectionMatrix(); }
addEventListener('resize', resize); resize(); go(+(query.get('room') || 1) - 1);

let last = performance.now(), acc = 0, n = 0, slow = 0;
const hud = $('#hud');
function frame(now) {
  requestAnimationFrame(frame);
  const raw = (now - last) / 1000, dt = Math.min(raw, .05); last = now;
  const k = (...c) => c.some(x => keys.has(x)) ? 1 : 0;
  let f = k('KeyW', 'ArrowUp') - k('KeyS', 'ArrowDown') - stick.y, s = k('KeyD', 'ArrowRight') - k('KeyA', 'ArrowLeft') + stick.x;
  const len = Math.max(1, Math.hypot(f, s)), sp = k('ShiftLeft', 'ShiftRight') ? 3.6 : 1.9; f *= sp / len; s *= sp / len;
  const sn = Math.sin(P.yaw), cs = Math.cos(P.yaw), tx = -sn * f + cs * s, ty = cs * f + sn * s, e = 1 - Math.exp(-dt * 11);
  P.vx += (tx - P.vx) * e; P.vy += (ty - P.vy) * e;
  if (Math.hypot(P.vx, P.vy) > .01) { move(P.vx * dt, P.vy * dt); mark(where()); }
  clock.value = now / 1000; if (pool?.normalMap) pool.normalMap.offset.set(now * .000018, now * .000011);
  P.eye += (P.z + EYE - P.eye) * (1 - Math.exp(-dt * 12));
  camera.position.set(P.x, P.eye, -P.y); camera.rotation.set(P.pitch, P.yaw, 0);
  renderer.render(scene, camera);
  // honest FPS readout + adaptive resolution
  acc += raw; n++;
  if (acc > .5) { const fps = n / acc; hud.textContent = Math.round(fps) + ' fps'; 
    if (window.__ready && document.hasFocus() && fps > 4) { slow = fps < 50 ? slow + 1 : 0; if (slow >= 3 && ratio > .7) { ratio = Math.max(.7, ratio * .85); renderer.setPixelRatio(ratio); resize(); slow = 0; } }
    acc = n = 0; }
}
requestAnimationFrame(frame);
// ?debug exposes hooks for automated checks: room jumps, collision walking, true GPU frame time (readPixels forces completion)
if (query.has('debug')) Object.assign(window, { __P: P, __go: go, __move: move, __info: renderer.info, __floorAt: floorAt, __view: (p, t) => { [P.x, P.y] = p; P.z = floorAt(...p); P.eye = P.z + EYE; [P.yaw, P.pitch] = look([...p, P.eye], t); },
  __bench(frames = 20) { const gl = renderer.getContext(), px = new Uint8Array(4), one = () => { P.yaw += .002; camera.position.set(P.x, P.eye, -P.y); camera.rotation.set(P.pitch, P.yaw, 0); renderer.render(scene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); };
    for (let i = 0; i < 3; i++) one(); const t = performance.now(); for (let i = 0; i < frames; i++) one(); return +((performance.now() - t) / frames).toFixed(1); }, __ratio: v => { ratio = v; renderer.setPixelRatio(v); resize(); } });
