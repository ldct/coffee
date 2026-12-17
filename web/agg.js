// Aggregated views for low zooms (big maps only): hexagons / pies / counties, coloured by chain.
// Uses app.js globals: map, data, chains, selected, INDIE, chainOf, matchesText, q, CFG.
const AGG = (() => {
  const MAXZ = 9;                       // aggregated view below this zoom; dots/badges above
  const NATIONAL = 100;                 // chains with >= this many places get their own colour as "leader"
  const OTHER = {id: 'otherchains', name: 'Other chain', color: '#9a948e'};
  let mode = localStorage.getItem('aggMode') || 'hex';
  let mx, my, cidx, chainList, county, counties, lastKey = '', area = null, pieBins = [], topSet = new Set();
  const PI = Math.PI;
  const merc = (lon, lat) => [(lon + 180) / 360, (1 - Math.log(Math.tan(PI / 4 + lat * PI / 360)) / PI) / 2];
  const unmerc = (x, y) => [x * 360 - 180, Math.atan(Math.sinh(PI * (1 - 2 * y))) * 180 / PI];
  const hex2rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, t) => { const A = hex2rgb(a), B = hex2rgb(b); return 'rgb(' + A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(',') + ')'; };

  function prep() {
    const n = data.features.length; mx = new Float64Array(n); my = new Float64Array(n); cidx = new Array(n);
    data.features.forEach((f, i) => { const [x, y] = merc(...f.geometry.coordinates); mx[i] = x; my[i] = y; cidx[i] = chainOf(f); });
  }
  // which points count: text filter applies; the chain selection is shown as a share instead of hiding points
  const included = i => !q.value.trim() || matchesText(data.features[i]);
  const leaderOf = (cnt) => { let best = null, bn = 0; for (const [c, k] of cnt) if (c !== INDIE && k > bn) { best = c; bn = k; } return best; };

  // colour + opacity for one area from its per-chain counts
  function paintOf(cnt, n) {
    if (!n) return {color: 'rgba(0,0,0,0)', op: 0};
    if (selected) {
      let k = 0;
      if (selected === 'otherchains') { for (const [c, v] of cnt) if (c !== INDIE && !topSet.has(c.id)) k += v; }
      else for (const [c, v] of cnt) if (c.id === selected) k += v;
      const col = selected === 'indie' ? INDIE.color : selected === 'otherchains' ? OTHER.color : chains[selected].color;
      const share = k / n;
      return {color: k ? mix('#f6efe6', col, Math.min(1, 0.25 + share * 1.5)) : '#efe9e1', op: Math.min(0.9, 0.45 + Math.log10(n) * 0.2), share, k};
    }
    const L = leaderOf(cnt);
    const c = !L ? INDIE : L.count >= NATIONAL ? L : OTHER;
    return {color: c.color, op: Math.min(0.88, 0.3 + Math.log10(n) * 0.28), leader: L};
  }

  // ---------- hexagons (pointy-top, fixed size per integer zoom, computed for a padded viewport) ----------
  function hexes(z) {
    const R = 20 / (512 * 2 ** z), S3 = Math.sqrt(3), bins = new Map();
    for (let i = 0; i < mx.length; i++) {
      if (mx[i] < area.x0 || mx[i] > area.x1 || my[i] < area.y0 || my[i] > area.y1 || !included(i)) continue;
      const qf = (S3 / 3 * mx[i] - my[i] / 3) / R, rf = (2 / 3 * my[i]) / R;
      let qq = Math.round(qf), rr = Math.round(rf), ss = Math.round(-qf - rf);
      const dq = Math.abs(qq - qf), dr = Math.abs(rr - rf), ds = Math.abs(ss + qf + rf);
      if (dq > dr && dq > ds) qq = -rr - ss; else if (dr > ds) rr = -qq - ss;
      const key = qq + ',' + rr; let b = bins.get(key);
      if (!b) bins.set(key, b = {qq, rr, n: 0, cnt: new Map()});
      b.n++; b.cnt.set(cidx[i], (b.cnt.get(cidx[i]) || 0) + 1);
    }
    const feats = [];
    for (const b of bins.values()) {
      const cx = R * S3 * (b.qq + b.rr / 2), cy = R * 1.5 * b.rr, ring = [];
      for (let k = 0; k <= 6; k++) { const a = PI / 180 * (60 * k - 30); ring.push(unmerc(cx + R * 0.97 * Math.cos(a), cy + R * 0.97 * Math.sin(a))); }
      feats.push({type: 'Feature', geometry: {type: 'Polygon', coordinates: [ring]}, properties: {n: b.n, ...props(b.cnt, b.n)}});
    }
    return feats;
  }
  function props(cnt, n) {
    const p = paintOf(cnt, n), top = [...cnt].sort((a, b) => b[1] - a[1]).slice(0, 4);
    return {color: p.color, op: p.op, top: JSON.stringify(top.map(([c, k]) => [c.id, k]))};
  }

  // ---------- pies: square grid per integer zoom, drawn on a canvas overlay ----------
  function pies(z) {
    const G = 76 / (512 * 2 ** z), bins = new Map();
    for (let i = 0; i < mx.length; i++) {
      if (mx[i] < area.x0 || mx[i] > area.x1 || my[i] < area.y0 || my[i] > area.y1 || !included(i)) continue;
      const key = Math.floor(mx[i] / G) + ',' + Math.floor(my[i] / G); let b = bins.get(key);
      if (!b) bins.set(key, b = {sx: 0, sy: 0, n: 0, cnt: new Map()});
      b.sx += mx[i]; b.sy += my[i]; b.n++; b.cnt.set(cidx[i], (b.cnt.get(cidx[i]) || 0) + 1);
    }
    return [...bins.values()].map(b => ({ll: unmerc(b.sx / b.n, b.sy / b.n), n: b.n, cnt: b.cnt}));
  }
  const cv = document.createElement('canvas'); cv.id = 'pies';
  function drawPies() {
    const on = mode === 'pies' && map.getZoom() < MAXZ;
    cv.style.display = on ? '' : 'none'; if (!on) return;
    const el = map.getContainer(), W = el.clientWidth, H = el.clientHeight, d = devicePixelRatio || 1;
    if (cv.width !== W * d || cv.height !== H * d) { cv.width = W * d; cv.height = H * d; cv.style.width = W + 'px'; cv.style.height = H + 'px'; }
    const g = cv.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, W, H);
    const sorted = [...pieBins].sort((a, b) => a.n - b.n);      // big pies on top
    for (const b of sorted) {
      const p = map.project(b.ll); b.r = Math.min(27, 4 + 1.5 * Math.sqrt(b.n)); b.px = p;
      if (p.x < -40 || p.y < -40 || p.x > W + 40 || p.y > H + 40) continue;
      // slices: chains in the bar's top set, then other chains, then independents
      const sl = new Map();
      for (const [c, k] of b.cnt) { const key = c === INDIE ? INDIE : topSet.has(c.id) ? c : OTHER; sl.set(key, (sl.get(key) || 0) + k); }
      const order = [...sl].sort((A, B) => (A[0] === INDIE) - (B[0] === INDIE) || (A[0] === OTHER) - (B[0] === OTHER) || B[1] - A[1]);
      let a = -PI / 2;
      for (const [c, k] of order) {
        const a2 = a + 2 * PI * k / b.n;
        g.beginPath(); g.moveTo(p.x, p.y); g.arc(p.x, p.y, b.r, a, a2); g.closePath();
        g.globalAlpha = selected && selected !== c.id ? 0.25 : 1; g.fillStyle = c.color; g.fill(); a = a2;
      }
      g.globalAlpha = 1; g.beginPath(); g.arc(p.x, p.y, b.r, 0, 2 * PI); g.lineWidth = 1.5; g.strokeStyle = '#3b2314'; g.stroke();
      if (b.r >= 16) { g.font = '700 11px system-ui,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
        g.lineWidth = 3; g.strokeStyle = '#fff'; const t = b.n >= 1000 ? (b.n / 1000).toFixed(1) + 'k' : b.n; g.strokeText(t, p.x, p.y); g.fillStyle = '#3b2314'; g.fillText(t, p.x, p.y); }
    }
  }

  // ---------- counties: per-county tallies set as feature-state ----------
  function paintCounties() {
    const cnts = counties.map(() => new Map()), ns = new Uint32Array(counties.length);
    for (let i = 0; i < mx.length; i++) {
      const c = county[i]; if (c === 65535 || !included(i)) continue;
      ns[c]++; cnts[c].set(cidx[i], (cnts[c].get(cidx[i]) || 0) + 1);
    }
    counties.forEach((f, i) => { const p = props(cnts[i], ns[i]); map.setFeatureState({source: 'agg-county', id: i}, {color: p.color, op: p.op, n: ns[i], top: p.top}); });
  }

  // ---------- legend + mode switch ----------
  const box = document.createElement('div'); box.id = 'aggbox';
  box.innerHTML = `<div class="modes">${['dots', 'hex', 'pies', 'counties'].map(m => `<button data-m="${m}">${{dots: 'Dots', hex: 'Hexagons', pies: 'Pies', counties: 'Counties'}[m]}</button>`).join('')}</div><div class="leg"></div>`;
  box.querySelectorAll('button').forEach(b => b.onclick = () => { mode = b.dataset.m; localStorage.setItem('aggMode', mode); lastKey = ''; refresh(); });
  function legend(leaders) {
    const L = box.querySelector('.leg'), z = map.getZoom();
    box.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.m === mode));
    if (mode === 'dots' || z >= MAXZ) { L.innerHTML = mode === 'dots' ? '' : `<small>Zoom out below ${MAXZ} to see ${mode}</small>`; return; }
    if (mode === 'pies') { L.innerHTML = `<small>Slices = chains in the bar above · size = number of shops · click a pie to zoom in</small>`; return; }
    if (selected) {
      const c = selected === 'indie' ? INDIE : selected === 'otherchains' ? OTHER : chains[selected];
      L.innerHTML = `<small>Share of <b>${esc(c.name)}</b></small><div class="ramp" style="background:linear-gradient(90deg,#efe9e1,${mix('#f6efe6', c.color, .25)},${c.color})"></div><small class="ends"><span>0%</span><span>50%+</span></small>`;
      return;
    }
    L.innerHTML = `<small>Colour = most common chain${mode === 'hex' ? ' in each hexagon' : ' in each county'} (independents ignored) · fainter = fewer shops</small>` +
      [...leaders].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([c, k]) => `<span class="lg"><i style="background:${c.color}"></i>${esc(c.name)}</span>`).join('');
  }

  function refresh() {
    if (!mx) return;
    const z = map.getZoom(), agg = mode !== 'dots' && z < MAXZ;
    map.setLayerZoomRange('boba-dot', mode === 'dots' ? 0 : MAXZ, 12.5);
    map.setLayoutProperty('agg-hex', 'visibility', agg && mode === 'hex' ? 'visible' : 'none');
    map.setLayoutProperty('agg-hex-line', 'visibility', agg && mode === 'hex' ? 'visible' : 'none');
    map.setLayoutProperty('agg-county', 'visibility', agg && mode === 'counties' ? 'visible' : 'none');
    map.setLayoutProperty('agg-county-line', 'visibility', agg && mode === 'counties' ? 'visible' : 'none');
    topSet = new Set(window.BAR_TOP || []);
    const zi = Math.round(z), b = map.getBounds();
    const [x0, y1] = merc(b.getWest(), Math.max(-85, b.getSouth())), [x1, y0] = merc(b.getEast(), Math.min(85, b.getNorth()));
    const inside = area && x0 >= area.x0 && x1 <= area.x1 && y0 >= area.y0 && y1 <= area.y1;
    const key = [mode, mode === 'counties' ? '' : zi, selected, q.value, mode === 'pies' ? '' : [...topSet].join()].join('|');
    if (agg && (key !== lastKey || (mode !== 'counties' && !inside))) {
      lastKey = key; const pw = (x1 - x0) * 0.6, ph = (y1 - y0) * 0.6;
      area = {x0: x0 - pw, x1: x1 + pw, y0: y0 - ph, y1: y1 + ph};
      const leaders = new Map(), note = p => { if (p.leader) { const c = p.leader.count >= NATIONAL ? p.leader : OTHER; leaders.set(c, (leaders.get(c) || 0) + 1); } };
      if (mode === 'hex') {
        const feats = hexes(zi); map.getSource('agg-hex').setData({type: 'FeatureCollection', features: feats});
        feats.forEach(f => { const t = JSON.parse(f.properties.top).find(([id]) => id !== 'indie'); if (t) note({leader: chains[t[0]]}); });
      } else if (mode === 'pies') pieBins = pies(zi);
      else if (mode === 'counties') { paintCounties(); counties.forEach((f, i) => { const s = map.getFeatureState({source: 'agg-county', id: i}); const t = s.top && JSON.parse(s.top).find(([id]) => id !== 'indie'); if (t) note({leader: chains[t[0]]}); }); }
      legend(leaders);
    } else if (!agg) legend(new Map());
    drawPies();
  }

  function popupFor(f, lngLat) {
    const top = JSON.parse(f.properties.top || (f.state && f.state.top) || '[]'), n = f.properties.n || f.state.n;
    const name = f.properties.name ? `<h3>${esc(f.properties.name)}</h3>` : '';
    new maplibregl.Popup().setLngLat(lngLat).setHTML(`<div class="pop">${name}<div><b>${n}</b> ${CFG.noun}s</div>` +
      top.map(([id, k]) => { const c = id === 'indie' ? INDIE : chains[id]; return `<div>${badgeHTML(c)} ${esc(c.name)}: ${k} (${Math.round(100 * k / n)}%)</div>`; }).join('') + `</div>`).addTo(map);
  }

  async function init() {
    prep();
    if (CFG.counties) {
      const [gj, buf] = await Promise.all([fetch(CFG.counties).then(r => r.json()), fetch('county.bin').then(r => r.arrayBuffer())]);
      counties = gj.features; county = new Uint16Array(buf);
      map.addSource('agg-county', {type: 'geojson', data: gj});
      const before = 'boba-dot';
      map.addLayer({id: 'agg-county', type: 'fill', source: 'agg-county', maxzoom: MAXZ, paint: {
        'fill-color': ['coalesce', ['feature-state', 'color'], 'rgba(0,0,0,0)'], 'fill-opacity': ['coalesce', ['feature-state', 'op'], 0]}}, before);
      map.addLayer({id: 'agg-county-line', type: 'line', source: 'agg-county', maxzoom: MAXZ, paint: {'line-color': '#fff', 'line-width': 0.4, 'line-opacity': 0.7}}, before);
      map.on('click', 'agg-county', e => { const f = e.features[0]; f.state = map.getFeatureState({source: 'agg-county', id: f.id}); if (f.state.n) popupFor(f, e.lngLat); });
    }
    map.addSource('agg-hex', {type: 'geojson', data: {type: 'FeatureCollection', features: []}});
    map.addLayer({id: 'agg-hex', type: 'fill', source: 'agg-hex', maxzoom: MAXZ, paint: {'fill-color': ['get', 'color'], 'fill-opacity': ['get', 'op']}}, 'boba-dot');
    map.addLayer({id: 'agg-hex-line', type: 'line', source: 'agg-hex', maxzoom: MAXZ, paint: {'line-color': ['get', 'color'], 'line-width': 0.6, 'line-opacity': 0.9}}, 'boba-dot');
    map.on('click', 'agg-hex', e => popupFor(e.features[0], e.lngLat));
    for (const l of ['agg-hex', 'agg-county']) { map.on('mouseenter', l, () => map.getCanvas().style.cursor = 'pointer'); map.on('mouseleave', l, () => map.getCanvas().style.cursor = ''); }
    map.getContainer().after(cv); map.getContainer().parentNode.append(box);   // pies under the share panel
    map.on('render', drawPies);
    map.on('moveend', refresh);
    map.on('click', e => {     // pies: click to zoom in
      if (mode !== 'pies' || map.getZoom() >= MAXZ) return;
      const hit = pieBins.find(b => b.px && Math.hypot(b.px.x - e.point.x, b.px.y - e.point.y) <= b.r);
      if (hit) map.easeTo({center: hit.ll, zoom: Math.min(MAXZ + 0.5, map.getZoom() + 2)});
    });
    refresh();
  }
  let timer = 0;
  const refreshSoon = () => { clearTimeout(timer); timer = setTimeout(refresh, 120); };
  return {init, refresh, refreshSoon};
})();
