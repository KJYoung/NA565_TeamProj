// Interactive point-cloud viewer for the "3D scans" tab.
// three.js and the scan files load only when the tab is first opened.
const panel = document.getElementById('scans');
const $ = id => document.getElementById(id);
const PALETTE = ['#1f77b4','#ff7f0e','#2ca02c','#d62728','#9467bd','#8c564b','#e377c2','#7f7f7f','#bcbd22','#17becf',
                 '#aec7e8','#ffbb78','#98df8a','#ff9896','#c5b0d5','#c49c94','#f7b6d2','#c7c7c7','#dbdb8d','#9edae5'];
let started = false;

// Room photos under the viewer. docs/scans/photos.json lists them per recording; each image may be
// .jpg, .jpeg or .png: if the listed file is missing, the other extensions are tried before the tile is dropped.
const EXTENSIONS = ['.jpg', '.png', '.jpeg', '.JPG', '.PNG', '.JPEG'];
const photoList = fetch('scans/photos.json').then(r => r.ok ? r.json() : {}).catch(() => ({}));

function photoTile(p) {
  const base = p.src.replace(/\.(jpe?g|png)$/i, ''), tried = new Set();
  const a = document.createElement('a'), img = document.createElement('img');
  a.target = '_blank'; a.rel = 'noopener';
  img.alt = p.alt || ''; img.loading = 'lazy'; img.decoding = 'async';
  const use = src => { tried.add(src); img.src = src; a.href = src; };
  img.addEventListener('error', () => {
    const next = [p.src, ...EXTENSIONS.map(e => base + e)].find(src => !tried.has(src));
    if (next) use(next); else a.remove();
  });
  use(p.src);
  a.append(img);
  return a;
}

async function showPhotos(key) {
  const items = (await photoList)[key] || [], box = $('scan-photos');
  box.replaceChildren(...items.map(photoTile));
  box.hidden = !items.length;
}
showPhotos(document.querySelector('#scan-filter :checked').value);
document.getElementById('scan-filter').addEventListener('change', e => showPhotos(e.target.value));

function startWhenVisible() {
  if (started || panel.hidden) return;
  started = true;
  start().catch(error => { $('scan-status').textContent = error.message; $('scan-status').hidden = false; });
}
new MutationObserver(startWhenVisible).observe(panel, {attributes: true, attributeFilter: ['hidden']});
startWhenVisible();

async function start() {
  const status = $('scan-status');
  status.textContent = 'Loading the viewer…';
  const THREE = await import('./vendor/three/three.module.min.js');
  const {OrbitControls} = await import('./vendor/three/OrbitControls.js');
  const canvas = $('scan-canvas');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({canvas, antialias: true}); }
  catch { throw new Error('This browser has WebGL turned off, so the 3D view cannot run here.'); }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x15181c);
  renderer.localClippingEnabled = true;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(46, 1, 0.02, 1000);
  camera.up.set(0, 0, 1);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  const ceiling = new THREE.Plane(new THREE.Vector3(0, 0, -1), 1e9);   // keeps points with z <= constant
  const material = new THREE.PointsMaterial({size: 1, vertexColors: true, sizeAttenuation: false, clippingPlanes: [ceiling]});
  const cache = new Map();
  let points = null, current = null, zRange = [0, 1];

  const resize = () => {
    const r = canvas.getBoundingClientRect();
    renderer.setSize(r.width, r.height, false);
    camera.aspect = r.width / Math.max(r.height, 1);
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(canvas);
  resize();

  const list = await (await fetch('scans/index.json')).json();
  async function load(entry) {
    if (cache.has(entry.key)) return cache.get(entry.key);
    const response = await fetch(entry.file);
    if (!response.ok) throw new Error('The scan could not be loaded.');
    const reader = response.body.getReader(), chunks = [];
    let received = 0;
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      chunks.push(value); received += value.length;
      status.textContent = `Loading ${entry.title}… ${Math.round(100 * received / entry.bytes)}%`;
    }
    const bytes = new Uint8Array(received);
    let offset = 0;
    for (const c of chunks) { bytes.set(c, offset); offset += c.length; }
    const n = entry.points, q = new Uint16Array(bytes.buffer, 0, n * 3), pos = new Float32Array(n * 3);
    const [ox, oy, oz] = entry.origin, [sx, sy, sz] = entry.step;
    const cx = ox + sx * 32767.5, cy = oy + sy * 32767.5, cz = oz + sz * 32767.5;   // centre near 0 for float precision
    for (let i = 0; i < n; i++) {
      pos[3*i] = ox + q[3*i] * sx - cx; pos[3*i+1] = oy + q[3*i+1] * sy - cy; pos[3*i+2] = oz + q[3*i+2] * sz - cz;
    }
    const data = {pos, rgb: new Uint8Array(bytes.buffer, n * 6, n * 3), label: new Uint8Array(bytes.buffer, n * 9, n)};
    cache.set(entry.key, data);
    return data;
  }

  function colours(entry, data) {
    const mode = $('scan-colour').querySelector(':checked').value;
    const n = entry.points, out = new Float32Array(n * 3);
    if (mode === 'rgb') {
      for (let i = 0; i < 3 * n; i++) out[i] = data.rgb[i] / 255;
    } else if (mode === 'label') {
      const pal = PALETTE.map(h => new THREE.Color(h));
      for (let i = 0; i < n; i++) { const c = pal[data.label[i] % pal.length]; out[3*i] = c.r; out[3*i+1] = c.g; out[3*i+2] = c.b; }
    } else {
      const low = new THREE.Color('#2b4c7e'), high = new THREE.Color('#f2c14e'), c = new THREE.Color();
      const span = zRange[1] - zRange[0] || 1;
      for (let i = 0; i < n; i++) {
        c.copy(low).lerp(high, Math.min(1, Math.max(0, (data.pos[3*i+2] - zRange[0]) / span)));
        out[3*i] = c.r; out[3*i+1] = c.g; out[3*i+2] = c.b;
      }
    }
    return new THREE.BufferAttribute(out, 3);
  }

  function setCut() {
    const f = Number($('scan-cut').value);
    ceiling.constant = f >= 1 ? 1e9 : zRange[0] + f * (zRange[1] - zRange[0]);
  }
  function setSize() {
    material.size = Number($('scan-size').value);   // pixels, as in the Frame Budget viewer
  }
  function frameView(pos) {
    // framed like the Frame Budget viewer: 1st-99th percentile box, seen from above at an angle
    const n = pos.length / 3, step = Math.max(1, Math.floor(n / 20000)), lo = [], hi = [];
    for (let a = 0; a < 3; a++) {
      const v = [];
      for (let i = 0; i < n; i += step) v.push(pos[3*i+a]);
      v.sort((x, y) => x - y);
      lo.push(v[Math.floor(v.length * .01)]); hi.push(v[Math.floor(v.length * .99)]);
    }
    zRange = [lo[2], hi[2]];
    const centre = new THREE.Vector3((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, (lo[2]+hi[2])/2);
    const r = Math.max(.4, .5 * Math.hypot(hi[0]-lo[0], hi[1]-lo[1], hi[2]-lo[2]));
    const half = Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * Math.min(1, camera.aspect));
    const distance = r / Math.sin(half) * .95;
    controls.target.copy(centre);
    camera.position.copy(centre).add(new THREE.Vector3(.52, -1, .69).normalize().multiplyScalar(distance));
    camera.near = Math.max(.005, r / 3000); camera.far = Math.max(1000, distance * 35); camera.updateProjectionMatrix();
    controls.update(); setCut();
  }

  async function show(key) {
    const entry = list.find(e => e.key === key) || list[0];
    current = entry;
    $('scan-label-name').textContent = entry.label === 'capture' ? 'Recording' : '600-frame block';
    status.textContent = `Loading ${entry.title}…`; status.hidden = false;
    const data = await load(entry);
    if (current !== entry) return;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(data.pos, 3));
    if (points) { scene.remove(points); points.geometry.dispose(); }
    points = new THREE.Points(geometry, material);
    scene.add(points);
    frameView(data.pos);
    geometry.setAttribute('color', colours(entry, data));
    setSize();
    status.hidden = true;
    const facts = entry.frames
      ? `${entry.frames.toLocaleString()} video frames · ${entry.blocks} blocks of 600 frames, 160 per VGGT-Ω pass · ${(entry.points / 1e6).toFixed(1)} M points shown, within 3 m of their camera`
      : `All 20 recordings in one ship frame · ${(entry.points / 1e6).toFixed(2)} M points shown`;
    $('scan-facts').textContent = facts;
  }

  $('scan-filter').addEventListener('change', e => show(e.target.value).catch(err => { status.textContent = err.message; }));
  $('scan-colour').addEventListener('change', () => {
    if (points && current) points.geometry.setAttribute('color', colours(current, cache.get(current.key)));
  });
  $('scan-size').addEventListener('input', setSize);
  $('scan-cut').addEventListener('input', setCut);
  $('scan-reset').addEventListener('click', () => points && frameView(points.geometry.attributes.position.array));

  (function loop() {
    if (!panel.hidden) { controls.update(); renderer.render(scene, camera); }
    requestAnimationFrame(loop);
  })();
  await show($('scan-filter').querySelector(':checked').value);
}
