const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const CFG = window.MAP;
const INDIE = {id: 'indie', name: 'Independent / other', color: '#b8a48e'};
const TOP_K = 8;            // chains shown individually in the bar; the rest become "Other chains"
let chains = {}, data, map = null, selected = null;   // selected = chain id filter (or null)

const chainOf = f => chains[f.properties.chain] || INDIE;
const initials = name => name.replace(/[^A-Za-z0-9& ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase() || '?';
const label = f => f.properties.name || f.properties.brand || '';
function badgeHTML(c) {
  if (c.logo) return `<span class="badge${c.aspect > 1.8 ? ' wide' : ''}" style="--c:${c.color};background-image:url(${c.logo})"></span>`;
  if (c === INDIE) return `<span class="badge" style="--c:${c.color};background-image:url(${CFG.icon})"></span>`;
  return `<span class="badge txt" style="--c:${c.color}">${esc(initials(c.name))}</span>`;
}
function popup(f) {
  const p = f.properties, c = chainOf(f), title = p.name || p.brand || '(unnamed)';
  return `<div class="pop"><h3>${badgeHTML(c)} ${esc(title)}</h3>
  ${c !== INDIE ? `<div>Chain: ${esc(c.name)}</div>` : ''}${p.cuisine ? `<div>Cuisine: ${esc(p.cuisine)}</div>` : ''}
  ${p.opening_hours ? `<div>Hours: ${esc(p.opening_hours)}</div>` : ''}
  ${p.website ? `<div><a href="${esc(p.website)}" target="_blank" rel="noopener">website</a></div>` : ''}
  <div><a href="https://www.openstreetmap.org/${esc(p.osm)}" target="_blank" rel="noopener">view / edit on OSM</a></div></div>`;
}

// ---------- map ----------
try {
  map = new maplibregl.Map({container: 'map', style: 'https://tiles.openfreemap.org/styles/positron',
    center: CFG.center, zoom: CFG.zoom, hash: true, attributionControl: false});
  map.on('error', e => console.error('map error', e.error && e.error.message));
  map.addControl(new maplibregl.NavigationControl(), 'top-right');
  map.addControl(new maplibregl.GeolocateControl({positionOptions: {enableHighAccuracy: true}}), 'top-right');
  map.addControl(new maplibregl.AttributionControl({customAttribution: 'Data: <a href="https://layercake.openstreetmap.us/">Layercake</a> / © OpenStreetMap contributors · logos © their owners'}));
} catch (e) {
  document.getElementById('map').innerHTML = '<p style="padding:6em 2em">This browser can’t draw the map (WebGL unavailable). The list still works.</p>';
  map = null;
}
const mapReady = map ? new Promise(r => map.on('load', r)) : Promise.reject();

// Round badge for a chain, drawn on a canvas: logo (or initials) inside a ring in the chain colour.
async function makeBadge(c) {
  if (c.logo && c.aspect > 1.8) return makePill(c);
  const S = 96, cv = document.createElement('canvas'); cv.width = cv.height = S;
  const g = cv.getContext('2d'), r = S / 2;
  g.beginPath(); g.arc(r, r, r - 3, 0, 2 * Math.PI); g.fillStyle = c.logo ? '#fff' : c.color; g.fill();
  if (c.logo) {
    const img = new Image(); img.src = c.logo; await img.decode();
    const box = S * 0.64, k = Math.min(box / img.width, box / img.height);
    g.save(); g.beginPath(); g.arc(r, r, r - 9, 0, 2 * Math.PI); g.clip();
    g.drawImage(img, r - img.width * k / 2, r - img.height * k / 2, img.width * k, img.height * k); g.restore();
  } else {
    const t = initials(c.name); g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.font = `800 ${t.length > 1 ? 34 : 42}px system-ui, sans-serif`; g.fillText(t, r, r + 2);
  }
  g.beginPath(); g.arc(r, r, r - 4.5, 0, 2 * Math.PI); g.lineWidth = 7; g.strokeStyle = c.logo ? c.color : '#fff'; g.stroke();
  g.beginPath(); g.arc(r, r, r - 1, 0, 2 * Math.PI); g.lineWidth = 2; g.strokeStyle = '#3b2314'; g.stroke();
  return g.getImageData(0, 0, S, S);
}

// Wide wordmark logos (Dunkin', Tim Hortons…) get a rounded pill instead of a circle.
async function makePill(c) {
  const H = 64, W = Math.round(Math.min(220, H * 0.62 * c.aspect + 30)), cv = document.createElement('canvas');
  cv.width = W; cv.height = H; const g = cv.getContext('2d');
  const pill = inset => { g.beginPath(); g.roundRect(inset, inset, W - 2 * inset, H - 2 * inset, H / 2 - inset); };
  pill(2); g.fillStyle = '#fff'; g.fill();
  const img = new Image(); img.src = c.logo; await img.decode();
  const k = Math.min((W - 30) / img.width, H * 0.55 / img.height);
  g.drawImage(img, (W - img.width * k) / 2, (H - img.height * k) / 2, img.width * k, img.height * k);
  pill(4.5); g.lineWidth = 6; g.strokeStyle = c.color; g.stroke();
  pill(1); g.lineWidth = 2; g.strokeStyle = '#3b2314'; g.stroke();
  return g.getImageData(0, 0, W, H);
}

async function initMap() {
  const cup = new Image(64, 64); cup.src = CFG.icon; await cup.decode(); map.addImage('generic', cup);
  for (const c of Object.values(chains)) map.addImage('chain-' + c.id, await makeBadge(c), {pixelRatio: 2});
  map.addSource('boba', {type: 'geojson', data});
  const colorExpr = ['match', ['get', 'chain'], ...Object.values(chains).flatMap(c => [c.id, c.color]), INDIE.color];
  map.addLayer({id: 'boba-dot', type: 'circle', source: 'boba', maxzoom: 12.5, paint: {
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 3.5, 12.5, 7],
    'circle-color': colorExpr, 'circle-stroke-color': '#3b2314', 'circle-stroke-width': 1.2}});
  map.addLayer({id: 'boba-icon', type: 'symbol', source: 'boba', minzoom: 12.5, layout: {
    'icon-image': ['case', ['has', 'chain'], ['concat', 'chain-', ['get', 'chain']], 'generic'],
    'icon-size': ['interpolate', ['linear'], ['zoom'], 12.5, ['case', ['has', 'chain'], .55, .3], 17, ['case', ['has', 'chain'], 1, .55]],
    'icon-allow-overlap': true,
    'text-field': ['step', ['zoom'], '', 15, ['coalesce', ['get', 'name'], ['get', 'brand']]],
    'text-size': 12, 'text-offset': [0, 1.9], 'text-anchor': 'top', 'text-optional': true, 'text-font': ['Noto Sans Regular']},
    paint: {'text-color': '#3b2314', 'text-halo-color': '#fff', 'text-halo-width': 1.5}});
  for (const l of ['boba-dot', 'boba-icon']) {
    map.on('click', l, e => new maplibregl.Popup().setLngLat(e.features[0].geometry.coordinates).setHTML(popup(e.features[0])).addTo(map));
    map.on('mouseenter', l, () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', l, () => map.getCanvas().style.cursor = '');
  }
  let raf = 0;
  map.on('move', () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; update(); }); });
  update();
}

// ---------- filters + live share bar + list ----------
const q = document.getElementById('q');
const matchesText = f => { const s = q.value.trim().toLowerCase(); return !s || [f.properties.name, f.properties.brand, chainOf(f).name].some(v => v && v.toLowerCase().includes(s)); };
const matchesChain = f => !selected || chainOf(f).id === selected || (selected === 'otherchains' && f._other);
function inView(f) {
  if (!map) return true;
  const b = map.getBounds(), [x, y] = f.geometry.coordinates;
  return b.contains([x, y]);
}

function update() {
  const visible = data.features.filter(f => inView(f) && matchesText(f));
  // tally by chain
  const counts = new Map();
  for (const f of visible) { const c = chainOf(f); counts.set(c, (counts.get(c) || 0) + 1); }
  const ranked = [...counts].filter(([c]) => c !== INDIE).sort((a, b) => b[1] - a[1]);
  const top = ranked.slice(0, TOP_K), rest = ranked.slice(TOP_K);
  const restSet = new Set(rest.map(([c]) => c.id));
  data.features.forEach(f => f._other = restSet.has(f.properties.chain));
  const segs = top.map(([c, n]) => ({c, n}));
  if (rest.length) segs.push({c: {id: 'otherchains', name: `${rest.length} other chain${rest.length > 1 ? "s" : ""}`, color: '#8d6e63'}, n: rest.reduce((s, [, n]) => s + n, 0)});
  if (counts.get(INDIE)) segs.push({c: INDIE, n: counts.get(INDIE)});
  renderBar(segs, visible.length);
  renderList(visible.filter(matchesChain));
  if (map && map.getLayer('boba-dot')) {
    const ids = selected === 'otherchains' ? [...restSet] : selected === 'indie' ? null : selected ? [selected] : null;
    let flt = null;
    if (selected === 'indie') flt = ['!', ['has', 'chain']];
    else if (ids) flt = ['in', ['get', 'chain'], ['literal', ids]];
    const s = q.value.trim().toLowerCase();
    if (s) {
      const txt = ['any', ...['name', 'brand'].map(k => ['in', s, ['downcase', ['coalesce', ['get', k], '']]]),
        ['in', ['get', 'chain'], ['literal', Object.values(chains).filter(c => c.name.toLowerCase().includes(s)).map(c => c.id)]]];
      flt = flt ? ['all', flt, txt] : txt;
    }
    map.setFilter('boba-dot', flt); map.setFilter('boba-icon', flt);
  }
}

const bar = document.getElementById('bar'), chips = document.getElementById('chips');
const segEls = new Map();
function renderBar(segs, total) {
  document.getElementById('share-n').textContent = total ? `In view: ${total} ${CFG.noun}${total > 1 ? 's' : ''}` : `No ${CFG.noun}s in view — pan around!`;
  document.getElementById('share-clear').hidden = !selected;
  const order = segs.map(s => s.c.id);
  // reuse elements by chain id so flex-grow transitions animate as you pan
  for (const [id, el] of segEls) if (!order.includes(id)) { el.style.flexGrow = 0; }
  segs.forEach(({c, n}) => {
    let el = segEls.get(c.id);
    if (!el) {
      el = document.createElement('div'); el.className = 'seg'; el.style.background = c.color;
      el.onclick = () => { selected = selected === c.id ? null : c.id; update(); };
      segEls.set(c.id, el);
    }
    const pct = 100 * n / total, w = bar.clientWidth * n / total;
    const wide = c.aspect > 1.8, logo = c.logo ? `<img src="${c.logo}" alt=""${wide ? ' class="wide"' : ''}>` : c === INDIE ? `<img src="${CFG.icon}" alt="">` : '';
    const showLogo = logo && w > (wide ? 70 : 30), txt = `${Math.round(pct)}%`;
    el.innerHTML = (showLogo ? logo : '') + (w > (showLogo ? (wide ? 110 : 64) : 34) ? txt : '');
    el.title = `${c.name}: ${n} (${pct.toFixed(1)}%)`;
    el.style.flexGrow = n;
    el.classList.toggle('dim', !!selected && selected !== c.id);
  });
  // keep DOM order = ranking; zero-width leftovers stay at the end
  [...order.map(id => segEls.get(id)), ...[...segEls].filter(([id]) => !order.includes(id)).map(([, el]) => el)].forEach(el => bar.appendChild(el));
  chips.innerHTML = segs.map(({c, n}) =>
    `<span class="chip${selected && selected !== c.id ? ' dim' : ''}" data-id="${c.id}" style="--c:${c.color}"><i></i>${esc(c.name)} <b>${Math.round(100 * n / total)}%</b></span>`).join('');
  chips.querySelectorAll('.chip').forEach(el => el.onclick = () => { selected = selected === el.dataset.id ? null : el.dataset.id; update(); });
}

const list = document.getElementById('list');
function renderList(feats) {
  document.getElementById('listhead').textContent = `${feats.length} in view${selected ? ' (filtered)' : ''} · click to zoom`;
  feats = [...feats].sort((a, b) => (!label(a)) - (!label(b)) || label(a).localeCompare(label(b)));
  list.replaceChildren(...feats.map(f => {
    const li = document.createElement('li'), c = chainOf(f);
    li.innerHTML = `${badgeHTML(c)}<span>${esc(label(f) || '(unnamed)')}<small>${esc(c !== INDIE ? c.name : (f.properties.cuisine || ''))}</small></span>`;
    li.onclick = () => { if (!map) return; map.flyTo({center: f.geometry.coordinates, zoom: 16});
      new maplibregl.Popup().setLngLat(f.geometry.coordinates).setHTML(popup(f)).addTo(map); };
    return li;
  }));
}
q.addEventListener('input', update);
document.getElementById('share-clear').onclick = () => { selected = null; update(); };

Promise.all([fetch('data.geojson').then(r => r.json()), fetch('chains.json').then(r => r.json())]).then(([d, cs]) => {
  data = d; cs.forEach(c => chains[c.id] = c);
  document.getElementById('count').textContent = data.features.length;
  update();
  mapReady.then(initMap, () => {});
});
