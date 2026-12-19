const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const CFG = window.MAP;
// Loading-state log: seconds since navigation start, so it lines up with the browser's network panel.
const log = (...a) => console.log(`[load ${(performance.now() / 1000).toFixed(2)}s]`, ...a);
log('app.js running');
// fetch() that logs when the response has fully arrived, with its size
const fetchLogged = (url, kind) => { log('fetch', url); return fetch(url).then(r => r[kind]()).then(v => {
  log('got', url, v.byteLength != null ? `${(v.byteLength / 1e6).toFixed(2)} MB` : Array.isArray(v) ? `${v.length} items` : v.features ? `${v.features.length} features` : ''); return v; }); };
const INDIE = {id: 'indie', name: 'Independent / other', color: '#b8a48e'};
const TOP_K = 8;
const TILES = !!CFG.tiles;  // big maps: PMTiles for drawing, points.bin + names.json for the live tally + list
const LIST_MAX = 400;            // chains shown individually in the bar; the rest become "Other chains"
let chains = {}, data, map = null, selected = null;   // selected = chain id filter (or null)
// Combined map: several countries in one view. Each country's dots switch on at its own zoom (below that, its regions are shown).
const CCS = CFG.countries || null;
const DOTS = CCS ? CCS.map(c => ({id: 'boba-dot-' + c.cc, base: ['==', ['get', 'cc'], c.cc], minzoom: c.aggMaxZoom || 5}))
                 : [{id: 'boba-dot', base: null}];
const SHOP_LAYERS = [...DOTS, {id: 'boba-icon', base: null}];

const chainOf = f => chains[f.properties.chain] || INDIE;
const initials = name => name.replace(/[^A-Za-z0-9& ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase()
  || [...name.replace(/[\s\p{P}]/gu, '')].slice(0, 2).join('') || '?';   // non-Latin names (さかい珈琲 -> さか)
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
const mapReady = map ? new Promise(r => map.on('load', () => { log('map style loaded'); r(); })) : Promise.reject();

// Round badge for a chain, drawn on a canvas: logo (or initials) inside a ring in the chain colour.
async function makeBadge(c) {
  if (c.logo && c.aspect > 1.8) return makePill(c);
  if (!c.logo) return textBadge(c);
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

function textBadge(c) {   // synchronous, so it can be made on demand in 'styleimagemissing'
  const S = 96, cv = document.createElement('canvas'); cv.width = cv.height = S;
  const g = cv.getContext('2d'), r = S / 2, t = initials(c.name);
  g.beginPath(); g.arc(r, r, r - 3, 0, 2 * Math.PI); g.fillStyle = c.color; g.fill();
  g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.font = `800 ${t.length > 1 ? 34 : 42}px system-ui, sans-serif`; g.fillText(t, r, r + 2);
  g.beginPath(); g.arc(r, r, r - 4.5, 0, 2 * Math.PI); g.lineWidth = 7; g.strokeStyle = '#fff'; g.stroke();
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
  const cup = new Image(64, 64); cup.src = CFG.icon;
  try { await cup.decode(); map.addImage('generic', cup); } catch (err) { console.warn('icon failed:', CFG.icon); }
  // Logo badges load in the background: they only show from zoom 12.5, so nothing waits for them. A logo that fails to load
  // (e.g. a 502 from the proxy) falls back to the initials badge instead of breaking the map.
  map.on('styleimagemissing', e => { const c = chains[e.id.replace(/^chain-/, '')]; if (c && !map.hasImage(e.id)) map.addImage(e.id, textBadge(c), {pixelRatio: 2}); });
  const withLogo = Object.values(chains).filter(c => c.logo);
  log(`loading ${withLogo.length} logo badges in the background`);
  Promise.all(withLogo.map(async c => {
    let img; try { img = await makeBadge(c); } catch (err) { console.warn('logo failed, using initials:', c.logo); img = textBadge(c); }
    const id = 'chain-' + c.id; if (map.hasImage(id)) map.removeImage(id); map.addImage(id, img, {pixelRatio: 2});
  })).then(() => log('logo badges done'));
  const SL = TILES ? {'source-layer': CFG.layer} : {};
  if (TILES) {
    const proto = new pmtiles.Protocol(); maplibregl.addProtocol('pmtiles', proto.tile);
    map.addSource('boba', {type: 'vector', url: 'pmtiles://' + new URL(CFG.tiles, location.href).href, attribution: ''});
  } else map.addSource('boba', {type: 'geojson', data});
  const colorExpr = ['match', ['get', 'chain'], ...Object.values(chains).flatMap(c => [c.id, c.color]), INDIE.color];
  for (const d of DOTS) map.addLayer({id: d.id, type: 'circle', source: 'boba', ...SL, maxzoom: 12.5, ...(d.base ? {filter: d.base} : {}), paint: {
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 1.6, 6, 2.2, 9, 3.5, 12.5, 7],
    'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 4, 0, 7, 0.6, 10, 1.2],
    'circle-color': colorExpr, 'circle-stroke-color': '#3b2314'}});
  map.addLayer({id: 'boba-icon', type: 'symbol', source: 'boba', ...SL, minzoom: 12.5, layout: {
    'icon-image': ['case', ['has', 'chain'], ['concat', 'chain-', ['get', 'chain']], 'generic'],
    'icon-size': ['interpolate', ['linear'], ['zoom'], 12.5, ['case', ['has', 'chain'], .55, .3], 17, ['case', ['has', 'chain'], 1, .55]],
    'icon-allow-overlap': true,
    'text-field': ['step', ['zoom'], '', 15, ['coalesce', ['get', 'name'], ['get', 'brand']]],
    'text-size': 12, 'text-offset': [0, 1.9], 'text-anchor': 'top', 'text-optional': true, 'text-font': ['Noto Sans Regular']},
    paint: {'text-color': '#3b2314', 'text-halo-color': '#fff', 'text-halo-width': 1.5}});
  for (const {id: l} of SHOP_LAYERS) {
    map.on('click', l, e => new maplibregl.Popup().setLngLat(e.features[0].geometry.coordinates).setHTML(popup(e.features[0])).addTo(map));
    map.on('mouseenter', l, () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', l, () => map.getCanvas().style.cursor = '');
  }
  log('shop layers added');
  let raf = 0;
  map.on('move', () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; update(); }); });
  update();
  if (TILES) { await AGG.init(); AGG.ready = true; log('region view ready'); }
}

// ---------- filters + live share bar + list ----------
const q = document.getElementById('q');
const matchesText = f => { const s = q.value.trim().toLowerCase(); return !s || [f.properties.name, f.properties.brand, chainOf(f).name].some(v => v && v.toLowerCase().includes(s)); };
const matchesChain = f => !selected || chainOf(f).id === selected || (selected === 'otherchains' && f._other);
let VB = null;   // view bounds, refreshed once per update()
function inView(f) {
  if (!VB) return true;
  const [x, y] = f.geometry.coordinates;
  return y >= VB.s && y <= VB.n && (VB.w <= VB.e ? x >= VB.w && x <= VB.e : x >= VB.w || x <= VB.e);
}

function update() {
  if (map) { const b = map.getBounds(); VB = {w: ((b.getWest() + 540) % 360) - 180, e: ((b.getEast() + 540) % 360) - 180, s: b.getSouth(), n: b.getNorth()};
             if (b.getEast() - b.getWest() >= 360) VB = null; }
  const visible = data.features.filter(f => inView(f) && matchesText(f));
  if (CCS) {   // which countries are in view (all shops, ignoring the text filter), for the header, the bar title and the region view
    const n = new Map(); for (const f of data.features) if (inView(f)) n.set(f.cc, (n.get(f.cc) || 0) + 1);
    window.CC_IN_VIEW = CCS.filter(c => n.has(c.cc));
    const byCC = new Map(); for (const f of visible) byCC.set(f.cc, (byCC.get(f.cc) || 0) + 1);
    window.CC_BREAKDOWN = byCC.size > 1 ? CCS.filter(c => byCC.has(c.cc)).map(c => `${c.short} ${byCC.get(c.cc).toLocaleString()}`).join(' · ') : '';
    document.getElementById('where').textContent = CC_IN_VIEW.length === 1 ? CC_IN_VIEW[0].name : CFG.where;
    document.querySelectorAll('#jump button').forEach(b => b.classList.toggle('on', CC_IN_VIEW.length === 1 && CC_IN_VIEW[0].cc === b.dataset.cc));
  }
  // tally by chain
  const counts = new Map();
  for (const f of visible) { const c = chainOf(f); counts.set(c, (counts.get(c) || 0) + 1); }
  const ranked = [...counts].filter(([c]) => c !== INDIE).sort((a, b) => b[1] - a[1]);
  const top = ranked.slice(0, TOP_K), rest = ranked.slice(TOP_K);
  const restSet = new Set(rest.map(([c]) => c.id));
  data.features.forEach(f => f._other = restSet.has(f.properties.chain));
  const segs = top.map(([c, n]) => ({c, n}));
  if (rest.length) segs.push({c: {id: 'otherchains', name: `${rest.length} other chain${rest.length > 1 ? "s" : ""}`, color: '#9a948e'}, n: rest.reduce((s, [, n]) => s + n, 0)});
  if (counts.get(INDIE)) segs.push({c: INDIE, n: counts.get(INDIE)});
  window.BAR_TOP = top.map(([c]) => c.id);
  renderBar(segs, visible.length);
  if (typeof AGG !== 'undefined' && AGG.ready) AGG.refreshSoon();
  renderList(visible.filter(matchesChain));
  if (map && map.getLayer('boba-icon')) {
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
    for (const L of SHOP_LAYERS) map.setFilter(L.id, L.base && flt ? ['all', L.base, flt] : L.base || flt);
  }
}

const bar = document.getElementById('bar'), chips = document.getElementById('chips');
const segEls = new Map();
function renderBar(segs, total) {
  document.getElementById('share-n').textContent = total ? `In view: ${total.toLocaleString()} ${CFG.noun}${total > 1 ? 's' : ''}` +
    (window.CC_BREAKDOWN ? ` (${CC_BREAKDOWN})` : '') : `No ${CFG.noun}s in view — pan around!`;
  document.getElementById('share-n').title = window.CC_BREAKDOWN ? 'Each country’s data counts coffee shops a little differently (e.g. France leaves out bars and bar-tabacs), so shares across countries are only roughly comparable.' : '';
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
  if (feats.length > LIST_MAX) {
    document.getElementById('listhead').textContent = `${feats.length.toLocaleString()} in view${selected ? ' (filtered)' : ''} · zoom in or filter to list them`;
    list.replaceChildren(); return;
  }
  document.getElementById('listhead').textContent = `${feats.length} in view${selected ? ' (filtered)' : ''} · click to zoom`;
  feats = [...feats].sort((a, b) => (!label(a)) - (!label(b)) || label(a).localeCompare(label(b)));
  list.replaceChildren(...feats.map(f => {
    const li = document.createElement('li'), c = chainOf(f);
    li.innerHTML = `${badgeHTML(c)}<span>${esc(label(f) || '(unnamed)')}<small>${esc(c !== INDIE ? c.name : (f.properties.cuisine || ''))}</small></span>`;
    li.onclick = () => { if (!map) return; map.flyTo({center: f.geometry.coordinates, zoom: 16});
      if (!TILES) { new maplibregl.Popup().setLngLat(f.geometry.coordinates).setHTML(popup(f)).addTo(map); return; }
      // tile mode: full properties live in the vector tiles; pick them up once the map has arrived
      map.once('idle', () => {
        const hit = map.querySourceFeatures('boba', {sourceLayer: CFG.layer}).find(t => t.properties.osm === f.properties.osm);
        new maplibregl.Popup().setLngLat(f.geometry.coordinates).setHTML(popup(hit || f)).addTo(map);
      });
    };
    return li;
  }));
}
q.addEventListener('input', update);
if (CCS) {   // jump buttons: one per country
  const nav = document.getElementById('jump');
  nav.innerHTML = CCS.map(c => `<button data-cc="${c.cc}">${esc(c.short)}</button>`).join('');
  nav.querySelectorAll('button').forEach(b => b.onclick = () => { const c = CCS.find(c => c.cc === b.dataset.cc); if (map) map.flyTo({center: c.center, zoom: c.zoom}); });
}
document.getElementById('share-clear').onclick = () => { selected = null; update(); };

async function loadPoints(cs) {   // points.bin: [u32 n][f32 lon*n][f32 lat*n][u16 chain*n] (chain 0 = independent, i = cs[i-1])
  const [buf, names] = await Promise.all([fetchLogged('points.bin', 'arrayBuffer'), fetchLogged('names.json', 'json')]);
  const n = new DataView(buf).getUint32(0, true), lon = new Float32Array(buf, 4, n), lat = new Float32Array(buf, 4 + 4 * n, n);
  const ci = new Uint16Array(buf, 4 + 8 * n, n), T = {n: 'node', w: 'way', r: 'relation'};
  const features = new Array(n);
  for (let i = 0; i < n; i++) features[i] = {properties: {name: names[i][0] || undefined, osm: T[names[i][1][0]] + '/' + names[i][1].slice(1),
    chain: ci[i] ? cs[ci[i] - 1].id : undefined}, geometry: {coordinates: [lon[i], lat[i]]}};
  if (CCS) for (const c of CCS) for (let i = c.start; i < c.end; i++) features[i].cc = c.cc;
  return {features};
}
Promise.all([TILES ? null : fetchLogged('data.geojson', 'json'), fetchLogged('chains.json', 'json')]).then(async ([d, cs]) => {
  data = TILES ? await loadPoints(cs) : d; cs.forEach(c => chains[c.id] = c);
  document.getElementById('count').textContent = data.features.length.toLocaleString();
  update();
  log(`share bar drawn (${data.features.length} shops); waiting for map style`);
  mapReady.then(initMap, () => {});
});
