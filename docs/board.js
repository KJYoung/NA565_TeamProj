'use strict';

const topics = document.querySelector('.topics');
const tabs = [...topics.querySelectorAll('a')];
const panels = tabs.map(tab => document.getElementById(tab.hash.slice(1)));
topics.setAttribute('role', 'tablist');
tabs.forEach((tab, index) => {
  tab.setAttribute('role', 'tab');
  tab.setAttribute('aria-controls', panels[index].id);
  panels[index].setAttribute('role', 'tabpanel');
  panels[index].tabIndex = 0;
});

function selectPanel(index) {
  tabs.forEach((tab, i) => {
    tab.setAttribute('aria-selected', String(i === index));
    tab.tabIndex = i === index ? 0 : -1;
    panels[i].hidden = i !== index;
  });
}
function activate(index) {
  selectPanel(index);
  if (location.hash !== tabs[index].hash) history.pushState(null, '', tabs[index].hash);
}
function panelFromAddress() {
  const index = tabs.findIndex(tab => tab.hash === location.hash);
  if (index >= 0) selectPanel(index);
  else if (!location.hash || location.hash === '#top') selectPanel(0);
}
selectPanel(0);
panelFromAddress();
window.addEventListener('hashchange', panelFromAddress);
window.addEventListener('popstate', panelFromAddress);
tabs.forEach((tab, index) => {
  tab.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    activate(index);
  });
  tab.addEventListener('keydown', event => {
    const indices = {ArrowRight: (index+1)%tabs.length, ArrowLeft: (index+tabs.length-1)%tabs.length, Home: 0, End: tabs.length-1};
    if (!(event.key in indices)) return;
    event.preventDefault();
    const next = indices[event.key];
    activate(next);
    tabs[next].focus();
  });
});

// These result CSVs contain only numeric values and comma-free method names.
async function loadRows(file) {
  const response = await fetch('data/' + file);
  if (!response.ok) throw new Error('Results unavailable');
  const [header, ...lines] = (await response.text()).trim().split(/\r?\n/);
  const fields = header.split(',');
  return lines.map(line => {
    const values = line.split(',');
    return Object.fromEntries(fields.map((key, i) => [key, values[i]]));
  });
}
function drawBars(container, rows, maximum) {
  const entries = rows.map(({name, value}) => {
    const row = document.createElement('div');
    row.className = 'bar-row';
    const label = document.createElement('span');
    label.className = 'bar-label';
    label.textContent = name;
    const track = document.createElement('span');
    track.className = 'bar-track';
    track.setAttribute('aria-hidden', 'true');
    const bar = document.createElement('span');
    bar.className = 'bar-fill';
    bar.style.width = (value / maximum * 100) + '%';
    track.append(bar);
    const number = document.createElement('span');
    number.className = 'bar-value';
    number.textContent = value.toFixed(2);
    row.append(label, track, number);
    return row;
  });
  container.replaceChildren(...entries);
}
async function bindResults(file, formId, containerId, render) {
  const form = document.getElementById(formId);
  const container = document.getElementById(containerId);
  try {
    const data = await loadRows(file);
    const update = () => render(data, form.querySelector(':checked').value, container);
    form.addEventListener('change', update);
    update();
  } catch {
    form.disabled = true;
    container.textContent = 'The chart could not be loaded. The CSV link above contains the results.';
  }
}
const descriptions = {
  'Sensor-guided': 'Sensor-guided methods receive the visible iPad depth cells.',
  'Sensor-scaled RGB': 'Eight RGB frames at stride 4. The iPad measurements determine metric scale.',
  'Native metric RGB': 'Native-scale predictions from eight views for π⁴ and one view for Depth Pro.'
};
bindResults('depth.csv', 'depth-filter', 'depth-bars', (data, group, container) => {
  const rows = data.filter(r => r.group === group && (group === 'Sensor-guided' || r.source_stride === '4' || r.condition === 'depthpro2-f1-s1'))
                   .map(r => ({name:r.model, value:Number(r.depth_mae_cm)}));
  const range = {'Sensor-guided':8,'Sensor-scaled RGB':20,'Native metric RGB':50}[group];
  drawBars(container, rows, range);
  document.getElementById('depth-protocol').textContent = descriptions[group] + ' Bar scale: 0–' + range + ' cm.';
});
const selectors = {
  uniform:'Uniform time',stratified_random:'Time-stratified random',arc_length:'Uniform distance',
  fps_cls:'DINOv3 CLS FPS',pose_fps:'Pose FPS',emeans_cls:'E-Means (CLS)',emeans_mean:'E-Means (patch mean)'
};
bindResults('frame-selection.csv', 'frame-filter', 'frame-bars', (data, budget, container) => {
  const rows = data.filter(r => r.k === budget).map(r => ({name:selectors[r.method],value:Number(r.depth_mae_cm)}));
  rows.sort((a,b) => a.value-b.value);
  drawBars(container, rows, 65);
});
const chart = document.getElementById('hit-chart');
document.getElementById('hit-filter').addEventListener('change', event => {
  const five = event.target.value === '5';
  const path = 'assets/03-layer-sweep' + (five ? '-hit5' : '') + '.webp';
  chart.src = path;
  chart.alt = five ? 'Exact Hit@5 peaks at VGGT L14 (68.5%) and VGGT-Ω L13 (57.4%).' : 'Exact Hit@1 peaks at VGGT L14 (37.6%) and VGGT-Ω L15 (38.5%).';
  document.getElementById('hit-enlarge').href = path;
  document.getElementById('hit-caption').textContent = five ? 'Hit@5 counts a match when any of the five highest-ranked cells is the exact reference cell.' : 'Hit@1 counts a match when the highest-ranked cell is the exact reference cell.';
});
