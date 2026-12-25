const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const CFG = window.MAP;
// Loading-state log: seconds since navigation start, so it lines up with the browser's network panel.
const now = () => performance.now() / 1000, secs = t => t.toFixed(2) + ' s';
let lastLog = 0;
const log = (...a) => { lastLog = now(); console.log(`[load ${lastLog.toFixed(2)}s]`, ...a); };
{ const n = performance.getEntriesByType('navigation')[0];
  log('app.js running' + (n ? ` (page: first byte ${secs(n.responseStart / 1000)}, complete ${secs(n.responseEnd / 1000)}; the rest is scripts)` : '')); }
// Until the first load is done (loadDone), a silent second gets a line saying what is still outstanding.
const pending = new Map();   // what -> start time
const track = (what, p) => { pending.set(what, now()); const end = () => pending.delete(what); p.then(end, end); return p; };
const srcName = {openmaptiles: 'basemap tiles', ne2_shaded: 'basemap relief', boba: 'shop dots', 'agg-county': 'region shapes', 'agg-country': 'country outlines', 'agg-world': 'other countries'};
let loading = true;
const srcState = {};   // source -> loaded?
function checkSources() {   // logs each map source as it finishes; returns the names of those still loading
  let ids = []; try { ids = Object.keys(map.getStyle().sources); } catch (e) { return []; }   // no map, or no style yet
  return ids.filter(id => {
    const ok = map.isSourceLoaded(id);
    if (ok && srcState[id] === false) log('drawn from:', srcName[id] || id, '(all tiles in view loaded)');
    srcState[id] = ok; return !ok;
  }).map(id => srcName[id] || id);
}
const waitTimer = setInterval(() => {
  if (document.hidden || now() - lastLog < 1) return;
  const src = checkSources(), t = now();
  if (t - lastLog < 1 || !(pending.size || src.length)) return;
  const p = [...pending].map(([k, s]) => `${k} (${(t - s).toFixed(1)} s)`);
  log('… still waiting for', [...p.slice(0, 4), ...(p.length > 4 ? [`${p.length - 4} more requests`] : []), ...(src.length ? ['map: ' + src.join(', ')] : [])].join('; '));
}, 250);
function loadDone(msg) { if (!loading) return; checkSources(); loading = false; clearInterval(waitTimer); log(msg); }
// fetch() that logs when the response has fully arrived, with its size, and the time to the first byte and for the download
const fetchLogged = (url, kind) => {
  log('fetch', url); const t0 = now(); let t1;
  return track(url, fetch(CFG.dataV ? `${url}?v=${CFG.dataV}` : url).then(r => { t1 = now(); return r[kind](); }).then(v => {
    const size = v.byteLength != null ? `${(v.byteLength / 1e6).toFixed(2)} MB, ` : Array.isArray(v) ? `${v.length} items, ` : v.features ? `${v.features.length} features, ` : '';
    log('got', url, `(${size}first byte ${secs(t1 - t0)}, download ${secs(now() - t1)})`); return v; })); };
const INDIE = {id: 'indie', name: 'Independent / other', color: '#b8a48e'};
const TOP_K = 8;
const TILES = !!CFG.tiles;  // big maps: PMTiles for drawing, per-country points.bin + names.json for the live tally + list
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
const detailsHTML = p => (p.cuisine ? `<div>Cuisine: ${esc(p.cuisine)}</div>` : '') + (p.opening_hours ? `<div>Hours: ${esc(p.opening_hours)}</div>` : '') +
  (p.website ? `<div><a href="${esc(p.website)}" target="_blank" rel="noopener">website</a></div>` : '');
function popup(f, pending) {   // pending: the details (cuisine, hours, website) aren't in f and are being fetched
  const p = f.properties, c = chainOf(f), title = p.name || p.brand || '(unnamed)';
  return `<div class="pop"><h3>${badgeHTML(c)} ${esc(title)}</h3>
  ${c !== INDIE ? `<div>Chain: ${esc(c.name)}</div>` : ''}${pending ? '<div class="pop-more">loading…</div>' : detailsHTML(p)}
  <div><a href="https://www.openstreetmap.org/${esc(p.osm)}" target="_blank" rel="noopener">view / edit on OSM</a></div></div>`;
}
// The shop tiles only carry name, osm, chain and cc; on the combined map a shop's website, hours and cuisine are in
// CC/details/K.json (dchunk shops per file, in points.bin order), fetched when its popup opens. The shop's index comes from its
// OSM ref in names.json, which is loaded (or loads now) with the country's shops.
async function shopDetails(f) {
  const p = f.properties, c = CCS && CCS.find(c => c.cc === p.cc);
  if (!c || !c.dchunk || !p.osm) return null;
  if (!c.storeP) ensureLoaded(c, c.aggMaxZoom);
  await c.storeP;
  const st = c.store; if (!st) throw new Error(`${c.cc} shops not loaded`);
  if (!st.idx) { st.idx = new Map(); st.names.forEach(([, ref], i) => st.idx.set(ref, i)); }
  const [t, id] = p.osm.split('/'), i = st.idx.get({node: 'n', way: 'w', relation: 'r'}[t] + id);
  if (i == null) return null;
  const k = Math.floor(i / c.dchunk), det = c.det = c.det || {};
  det[k] = det[k] || fetchLogged(`${c.cc}/details/${k}.json`, 'json').catch(err => { delete det[k]; throw err; });
  const d = (await det[k])[i % c.dchunk] || [];
  return {website: d[0], opening_hours: d[1], cuisine: d[2]};
}
function openPopup(f) {
  const pop = new maplibregl.Popup().setLngLat(f.geometry.coordinates).setHTML(popup(f, TILES)).addTo(map);
  if (!TILES) return;
  const fill = html => { const el = pop.getElement() && pop.getElement().querySelector('.pop-more'); if (el) el.outerHTML = html; };
  shopDetails(f).then(d => fill(d ? detailsHTML(d) : ''),
                      err => { console.warn('shop details failed:', err); fill('<div class="pop-more">details couldn’t be loaded</div>'); });
}

// ---------- tile archives ----------
// Each byte range gets its own URL (&r=...). Chrome's HTTP cache runs requests for one URL one at a time, so with plain Range
// requests the tiles would arrive one after another, a round trip each. The server ignores the r parameter.
class RangeSource extends (window.pmtiles ? pmtiles.FetchSource : Object) {
  getKey() { return this.key; }
  async getBytes(offset, length, signal, etag) {
    const s = new pmtiles.FetchSource(`${this.key}${this.key.includes('?') ? '&' : '?'}r=${offset}-${offset + length - 1}`);
    const p = s.getBytes(offset, length, signal, etag);
    if (!loading) return p;
    const what = `${this.key.replace(/.*\/|\?.*/g, '')} ${offset ? 'bytes ' + offset : 'header'}`, t0 = now();
    const r = await track(what, p);
    if (loading) log('got', what, `(${(r.data.byteLength / 1e3).toFixed(1)} KB, ${secs(now() - t0)})`);
    return r;
  }
}
const tileURL = f => new URL(f, location.href).href;
const proto = TILES ? new pmtiles.Protocol() : null;
if (TILES) {
  maplibregl.addProtocol('pmtiles', proto.tile);
  for (const f of [CFG.regions, CFG.tiles]) if (f) {   // read the headers now instead of after the map style has loaded
    const src = new RangeSource(tileURL(f)); src.key = tileURL(f);
    const a = new pmtiles.PMTiles(src); proto.add(a); a.getHeader().catch(err => console.warn('tile header failed:', f, err));
  }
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
if (map) {
  map.once('styledata', () => log('basemap style parsed; loading basemap tiles'));
  map.on('sourcedata', () => { if (loading) checkSources(); });
}
const mapReady = map ? track('basemap', new Promise(r => map.on('load', () => { log('map style loaded'); r(); }))) : Promise.reject();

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
  // Badges are made on demand, when the icon layer (zoom 12.5+) first needs a chain's image: the initials badge at once, so
  // nothing is missing, then the logo badge replaces it once the logo has loaded. Each logo is requested once; one that fails
  // to load (e.g. a 502 from the proxy) just leaves the initials badge.
  const logoTried = new Set();
  map.on('styleimagemissing', e => {
    const id = e.id, c = chains[id.replace(/^chain-/, '')];
    if (!c || map.hasImage(id)) return;
    map.addImage(id, textBadge(c), {pixelRatio: 2});
    if (!c.logo || logoTried.has(id)) return;
    logoTried.add(id);
    makeBadge(c).then(img => { if (map.hasImage(id)) map.removeImage(id); map.addImage(id, img, {pixelRatio: 2}); })
      .catch(() => console.warn('logo failed, using initials:', c.logo));
  });
  const SL = TILES ? {'source-layer': CFG.layer} : {};
  if (TILES) {
    map.addSource('boba', {type: 'vector', url: 'pmtiles://' + tileURL(CFG.tiles), attribution: ''});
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
    map.on('click', l, e => openPopup(e.features[0]));
    map.on('mouseenter', l, () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', l, () => map.getCanvas().style.cursor = '');
  }
  log('shop layers added');
  let raf = 0;
  map.on('move', () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; update(); }); });
  update();
  if (TILES) { await AGG.init(); AGG.ready = true; log('region view ready'); }
  else map.once('idle', () => loadDone('map idle (shops on screen)'));
}

// ---------- shops: typed arrays, bucketed into 1° grid cells ----------
// A store holds the lon/lat/chain index of every shop of one country (on the combined map; the whole map otherwise), plus names
// for the list. Counting the shops in view only looks at the grid cells that overlap the view, and inside a cell that lies
// wholly in view it doesn't test points at all. Chains are referred to by index: CH[0] = independent, CH[i] = chains.json[i-1].
let CH = [INDIE], CHI = {indie: 0}, STORES = [], counts = new Int32Array(1);
const CELL = 2 ** 21;   // key = cell * CELL + index (a store holds < 2M shops)
const cellKey = (x, y) => Math.min(179, Math.floor(y + 90)) * 360 + Math.min(359, Math.floor(x + 180));
function makeStore(props, lon, lat, ci, names, feats) {
  const n = lon.length, key = new Float64Array(n);
  for (let i = 0; i < n; i++) key[i] = cellKey(lon[i], lat[i]) * CELL + i;
  key.sort();
  const order = new Uint32Array(n), cx = [], cy = [], starts = [];
  for (let j = 0, prev = -1; j < n; j++) {
    const c = Math.floor(key[j] / CELL); order[j] = key[j] - c * CELL;
    if (c !== prev) { cx.push(c % 360 - 180); cy.push(Math.floor(c / 360) - 90); starts.push(j); prev = c; }
  }
  starts.push(n);
  const st = {...props, n, lon, lat, ci, names, feats, order, cx: Int16Array.from(cx), cy: Int16Array.from(cy), starts: Uint32Array.from(starts),
              mask: null, all: 0, vis: 0};
  maskStore(st);
  return st;
}
// a shop as a GeoJSON-like feature, for popups and the list
function featureOf(st, i) {
  if (st.feats) return st.feats[i];
  const T = {n: 'node', w: 'way', r: 'relation'}, [name, ref] = st.names[i];
  return {properties: {name: name || undefined, osm: T[ref[0]] + '/' + ref.slice(1), chain: st.ci[i] ? CH[st.ci[i]].id : undefined, cc: st.cc},
          geometry: {coordinates: [st.lon[i], st.lat[i]]}};
}

// ---------- combined map: countries load lazily ----------
// At the start only chains.json, countries.geojson (outlines, chain totals, the 1° cells that have shops) and world.json are
// fetched. A country's precomputed region counts (CC/regions.json) load when it is in view from zoom WORLDZ - 0.5, and its shops
// (CC/points.bin + names.json) shortly before its dots appear. What the share bar counts for a country in view:
//   zoom >= its aggMaxZoom (dots): the shops in view, text filter on shop and chain names;
//   zoom >= WORLDZ (regions): the regions whose label point is in view, text filter on chain names only;
//   below that (whole countries): the country's totals.
// Until a file has arrived, the next coarser level stands in for it.
const WORLDZ = CCS ? CFG.worldMaxZoom || 0 : 0;
function cellsInView(c) { for (let k = 0; k < c.cx.length; k++) if (cellIn(c.cx[k], c.cy[k])) return true; return false; }
function regionsOf(j) {   // regions.json -> typed arrays: label point, shops, and the [chain, count] pairs of region r in off[r]..off[r+1]
  const R = j.regions, m = R.length, off = new Uint32Array(m + 1);
  for (let r = 0; r < m; r++) off[r + 1] = off[r] + R[r][3].length / 2;
  const lx = new Float32Array(m), ly = new Float32Array(m), n = new Uint32Array(m), pc = new Uint16Array(off[m]), pk = new Uint32Array(off[m]);
  R.forEach(([x, y, k, p], r) => { lx[r] = x; ly[r] = y; n[r] = k; for (let t = 0; t < p.length; t += 2) { pc[off[r] + t / 2] = p[t]; pk[off[r] + t / 2] = p[t + 1]; } });
  return {start: j.start, m, lx, ly, n, off, pc, pk};
}
const retry = (c, k) => err => { console.error(`loading ${c.cc} ${k} failed`, err); setTimeout(() => { c[k] = null; update(); }, 5000); };
function ensureLoaded(c, z) {
  if (!c.regsP && z >= WORLDZ - 0.5)
    c.regsP = fetchLogged(`${c.cc}/regions.json`, 'json').then(j => {
      c.regs = regionsOf(j); if (typeof AGG !== 'undefined' && AGG.ready) AGG.paintCountry(c); update(); }).catch(retry(c, 'regsP'));
  if (!c.storeP && z >= c.aggMaxZoom - 0.75)
    c.storeP = Promise.all([fetchLogged(`${c.cc}/points.bin`, 'arrayBuffer'), fetchLogged(`${c.cc}/names.json`, 'json')]).then(([buf, names]) => {
      const n = new DataView(buf).getUint32(0, true);   // [u32 n][f32 lon*n][f32 lat*n][u16 chain*n]
      c.store = makeStore({cc: c.cc}, new Float32Array(buf, 4, n), new Float32Array(buf, 4 + 4 * n, n), new Uint16Array(buf, 4 + 8 * n, n), names);
      STORES.push(c.store); update(); }).catch(retry(c, 'storeP'));
}
function tallyRegions(c) {   // regions whose label point is in view
  const {m, lx, ly, n, off, pc, pk} = c.regs; let all = 0, vis = 0;
  for (let r = 0; r < m; r++) {
    if (VB && !ptIn(lx[r], ly[r])) continue;
    all += n[r];
    for (let t = off[r]; t < off[r + 1]; t++) { if (chainText && !chainText[pc[t]]) continue; counts[pc[t]] += pk[t]; vis += pk[t]; }
  }
  c.all = all; c.vis = vis;
}
function tallyCountry(c) {
  let vis = 0;
  for (let t = 0; t < c.counts.length; t += 2) { const ch = c.counts[t], k = c.counts[t + 1]; if (chainText && !chainText[ch]) continue; counts[ch] += k; vis += k; }
  c.all = c.n; c.vis = vis;
}

// ---------- filters + live share bar + list ----------
const q = document.getElementById('q');
let qText = '', chainText = null;   // chainText[ci] = 1 if the chain's name (or a name its shops commonly go by, c.alt) matches the text filter
function maskStore(st) {   // mask of the store's shops matching the text (name, brand or chain name); null = no filter
  if (!qText) { st.mask = null; return; }
  st.lower = st.lower || (st.feats ? st.feats.map(f => [f.properties.name, f.properties.brand].filter(Boolean).join('\n').toLowerCase())
                                   : st.names.map(([name]) => (name || '').toLowerCase()));
  const m = st.mask = new Uint8Array(st.n);
  for (let i = 0; i < st.n; i++) m[i] = chainText[st.ci[i]] || st.lower[i].includes(qText);
}
function applyText() {
  qText = q.value.trim().toLowerCase();
  chainText = qText ? Uint8Array.from(CH, c => c.name.toLowerCase().includes(qText) || (c.alt || []).some(s => s.includes(qText))) : null;
  STORES.forEach(maskStore);
}
let VB = null;   // view bounds, refreshed once per update(); null = the whole world
const ptIn = (x, y) => y >= VB.s && y <= VB.n && (VB.w <= VB.e ? x >= VB.w && x <= VB.e : x >= VB.w || x <= VB.e);
function cellIn(x0, y0) {   // 0 = outside the view, 1 = partly inside, 2 = wholly inside
  if (!VB) return 2;
  if (y0 + 1 < VB.s || y0 > VB.n) return 0;
  const yin = y0 >= VB.s && y0 + 1 <= VB.n;
  const xout = VB.w <= VB.e ? x0 + 1 < VB.w || x0 > VB.e : x0 + 1 < VB.w && x0 > VB.e;
  const xin = VB.w <= VB.e ? x0 >= VB.w && x0 + 1 <= VB.e : x0 >= VB.w || x0 + 1 <= VB.e;
  return xout ? 0 : xin && yin ? 2 : 1;
}
// add the store's shops in view (matching the text filter) to counts[]; st.all = shops in view, st.vis = those matching the text
function tally(st) {
  const {lon, lat, ci, order, cx, cy, starts, mask} = st; let all = 0, vis = 0;
  for (let c = 0; c < cx.length; c++) {
    const r = cellIn(cx[c], cy[c]); if (!r) continue;
    for (let j = starts[c], e = starts[c + 1]; j < e; j++) {
      const i = order[j];
      if (r === 1 && !ptIn(lon[i], lat[i])) continue;
      all++; if (mask && !mask[i]) continue;
      vis++; counts[ci[i]]++;
    }
  }
  st.all = all; st.vis = vis;
}
// shops of the given stores in view that match the text filter and pass ok(chain index), as [store, index] pairs
function collect(stores, ok) {
  const out = [];
  for (const st of stores) {
    const {lon, lat, ci, order, cx, cy, starts, mask} = st;
    for (let c = 0; c < cx.length; c++) {
      const r = cellIn(cx[c], cy[c]); if (!r) continue;
      for (let j = starts[c], e = starts[c + 1]; j < e; j++) {
        const i = order[j];
        if ((r === 1 && !ptIn(lon[i], lat[i])) || (mask && !mask[i]) || !ok(ci[i])) continue;
        out.push([st, i]);
      }
    }
  }
  return out;
}

let restMask = new Uint8Array(1), lastFilter = '', lastHead = '', lastDots = '';
function update() {
  if (CCS && !CCS[0].cx) return;   // countries.geojson not loaded yet
  if (map) { const b = map.getBounds(); VB = {w: ((b.getWest() + 540) % 360) - 180, e: ((b.getEast() + 540) % 360) - 180, s: b.getSouth(), n: b.getNorth()};
             if (b.getEast() - b.getWest() >= 360) VB = null; }
  const z = map ? map.getZoom() : 99;
  counts.fill(0);
  let total = 0, shops = STORES, listable = true;   // listable: every country in view is counted shop by shop
  if (CCS) {
    shops = [];
    for (const c of CCS) {
      c.all = c.vis = 0; c.mode = null;
      if (!cellsInView(c)) continue;
      ensureLoaded(c, z);
      if (z >= c.aggMaxZoom && c.store) { tally(c.store); c.all = c.store.all; c.vis = c.store.vis; c.mode = 'shops'; shops.push(c.store); }
      else if (z >= WORLDZ && c.regs) { tallyRegions(c); c.mode = 'regions'; }
      else { tallyCountry(c); c.mode = 'country'; }
      if (c.mode !== 'shops' && c.all) listable = false;
      total += c.vis;
    }
    // a country's dot layer only while it is in view: with one dot layer in its zoom range MapLibre fetches coffee.pmtiles for the
    // whole view (US dots from zoom 5 would pull in Europe's tiles at zoom 5.5, 1.3 MB, while Europe still shows regions)
    const dots = CCS.map(c => c.mode ? 1 : 0).join('');
    if (map && map.getLayer(DOTS[0].id) && dots !== lastDots) {
      lastDots = dots; CCS.forEach((c, k) => map.setLayoutProperty(DOTS[k].id, 'visibility', c.mode ? 'visible' : 'none'));
    }
    // which countries are in view (all shops, ignoring the text filter), for the header, the bar title and the region view
    window.CC_IN_VIEW = CCS.filter(c => c.all);
    const byCC = CCS.filter(c => c.vis);
    window.CC_BREAKDOWN = byCC.length > 1 ? byCC.map(c => `${c.short} ${c.vis.toLocaleString()}`).join(' · ') : '';
    const head = CC_IN_VIEW.length === 1 ? CC_IN_VIEW[0].cc : '';
    if (head !== lastHead) {
      lastHead = head;
      document.querySelectorAll('#jump button').forEach(b => b.classList.toggle('on', b.dataset.cc === head));
    }
  } else for (const st of STORES) { tally(st); total += st.vis; }
  // tally by chain
  const ranked = [];
  for (let c = 1; c < counts.length; c++) if (counts[c]) ranked.push([c, counts[c]]);
  ranked.sort((a, b) => b[1] - a[1]);
  const top = ranked.slice(0, TOP_K), rest = ranked.slice(TOP_K);
  restMask.fill(0); for (const [c] of rest) restMask[c] = 1;
  const segs = top.map(([c, n]) => ({c: CH[c], n}));
  const restN = rest.reduce((s, [, n]) => s + n, 0);
  if (rest.length) segs.push({c: {id: 'otherchains', name: `${rest.length} other chain${rest.length > 1 ? "s" : ""}`, color: '#9a948e'}, n: restN});
  if (counts[0]) segs.push({c: INDIE, n: counts[0]});
  window.BAR_TOP = top.map(([c]) => CH[c].id);
  renderBar(segs, total);
  if (typeof AGG !== 'undefined' && AGG.ready) AGG.refreshSoon();
  // the list: only when every country in view is counted shop by shop, and few enough shops pass the chain selection
  const sel = selected === 'otherchains' ? null : selected ? CHI[selected] : null;
  const ok = !selected ? () => true : selected === 'otherchains' ? c => restMask[c] === 1 : c => c === sel;
  const listN = !selected ? total : selected === 'otherchains' ? restN : sel != null ? counts[sel] : 0;
  renderList(listable && listN <= LIST_MAX ? collect(shops, ok) : listN, !listable);
  // map filters: only when the selection or the text changes
  const key = [selected, qText, selected === 'otherchains' ? rest.map(([c]) => c).join() : ''].join('|');
  if (map && map.getLayer('boba-icon') && key !== lastFilter) {
    lastFilter = key;
    let flt = null;
    if (selected === 'indie') flt = ['!', ['has', 'chain']];
    else if (selected === 'otherchains') flt = ['in', ['get', 'chain'], ['literal', rest.map(([c]) => CH[c].id)]];
    else if (selected) flt = ['in', ['get', 'chain'], ['literal', [selected]]];
    if (qText) {
      const txt = ['any', ...['name', 'brand'].map(k => ['in', qText, ['downcase', ['coalesce', ['get', k], '']]]),
        ['in', ['get', 'chain'], ['literal', CH.filter((c, i) => i && chainText[i]).map(c => c.id)]]];
      flt = flt ? ['all', flt, txt] : txt;
    }
    for (const L of SHOP_LAYERS) map.setFilter(L.id, L.base && flt ? ['all', L.base, flt] : L.base || flt);
  }
}

const bar = document.getElementById('bar'), chips = document.getElementById('chips');
const segEls = new Map();
let lastBar = '';
function renderBar(segs, total) {
  const key = [total, selected, window.CC_BREAKDOWN, bar.clientWidth, ...segs.map(s => s.c.id + ':' + s.n)].join('|');
  if (key === lastBar) return;   // nothing changed since the last frame
  lastBar = key;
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
let lastList = '';
function renderList(items, zoomIn) {   // a number (too many to list, or zoomIn: some country in view is only counted by region) or [store, index] pairs
  const key = typeof items === 'number' ? `n${items}|${selected}|${zoomIn}` : selected + '|' + items.map(([st, i]) => st.cc + i).join();
  if (key === lastList) return;
  lastList = key;
  if (typeof items === 'number') {
    document.getElementById('listhead').textContent = `${items.toLocaleString()} in view${selected ? ' (filtered)' : ''} · ${zoomIn ? 'zoom in' : 'zoom in or filter'} to list them`;
    list.replaceChildren(); return;
  }
  document.getElementById('listhead').textContent = `${items.length} in view${selected ? ' (filtered)' : ''} · click to zoom`;
  const feats = items.map(([st, i]) => featureOf(st, i)).sort((a, b) => (!label(a)) - (!label(b)) || label(a).localeCompare(label(b)));
  list.replaceChildren(...feats.map(f => {
    const li = document.createElement('li'), c = chainOf(f);
    li.innerHTML = `${badgeHTML(c)}<span>${esc(label(f) || '(unnamed)')}<small>${esc(c !== INDIE ? c.name : (f.properties.cuisine || ''))}</small></span>`;
    li.onclick = () => { if (!map) return; map.flyTo({center: f.geometry.coordinates, zoom: 16}); openPopup(f); };
    return li;
  }));
}
q.addEventListener('input', () => { applyText(); update(); });
if (CCS) {   // jump buttons: one per country (CFG.jump lists the ones to show, if not all)
  const nav = document.getElementById('jump');
  const jump = CFG.jump ? CFG.jump.map(cc => CCS.find(c => c.cc === cc)).filter(Boolean) : CCS;
  nav.innerHTML = jump.map(c => `<button data-cc="${c.cc}">${esc(c.short)}</button>`).join('');
  nav.querySelectorAll('button').forEach(b => b.onclick = () => { const c = CCS.find(c => c.cc === b.dataset.cc); if (map) map.flyTo({center: c.center, zoom: c.zoom}); });
}
document.getElementById('share-clear').onclick = () => { selected = null; update(); };

function geojsonStore(d) {   // small maps: plain GeoJSON with full properties
  const f = d.features;
  return makeStore({cc: ''}, Float32Array.from(f, x => x.geometry.coordinates[0]), Float32Array.from(f, x => x.geometry.coordinates[1]),
                   Uint16Array.from(f, x => CHI[x.properties.chain] || 0), null, f);
}
Promise.all([TILES ? null : fetchLogged('data.geojson', 'json'), fetchLogged('chains.json', 'json'),
             CCS ? fetchLogged(CFG.countriesGeo, 'json') : null]).then(([d, cs, cgj]) => {
  cs.forEach((c, i) => { chains[c.id] = c; CH[i + 1] = c; CHI[c.id] = i + 1; });
  counts = new Int32Array(CH.length); restMask = new Uint8Array(CH.length);
  data = d;
  let n;
  if (CCS) {   // countries.geojson: per country the shop total, chain totals, first region id and region count, cells with shops
    window.COUNTRIES_GJ = cgj;
    CCS.forEach((c, k) => {
      const p = cgj.features[k].properties; if (p.cc !== c.cc) throw new Error('countries.geojson out of order');
      Object.assign(c, {k, n: p.n, counts: p.counts, rstart: p.rstart, rcount: p.rcount, dchunk: p.dchunk,
                        cx: Int16Array.from(p.cells, v => v % 360 - 180), cy: Int16Array.from(p.cells, v => Math.floor(v / 360) - 90)});
    });
    n = CCS.reduce((s, c) => s + c.n, 0);
  } else { STORES = [geojsonStore(d)]; n = STORES[0].n; }
  document.getElementById('count').textContent = n.toLocaleString();
  applyText(); update();
  log(`share bar drawn (${n} shops); waiting for map style`);
  mapReady.then(initMap, () => {});
});
