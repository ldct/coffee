// Region view for low zooms (big maps only): each region (US county, Japanese municipality, French département) coloured by its most common chain,
// or by the share of the chain selected in the bar. Dots/badges take over from MAXZ.
// Uses app.js globals: map, data, chains, selected, INDIE, chainOf, matchesText, q, CFG, esc, badgeHTML.
const AGG = (() => {
  const MAXZ = CFG.aggMaxZoom || 5;     // regions below this zoom, dots above
  const UNIT = CFG.regionNoun || 'county';
  const NATIONAL = 100;                 // chains with >= this many places get their own colour as "leader"
  const OTHER = {id: 'otherchains', name: 'Other chain', color: '#9a948e'};
  const SOLO = {id: 'indieonly', name: 'Only independents', color: CFG.indieRegionColor || '#a48bbf'};   // distinct from the beige basemap
  let cidx, county, counties, lastKey = '', topSet = new Set();
  const hex2rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, t) => { const A = hex2rgb(a), B = hex2rgb(b); return 'rgb(' + A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(',') + ')'; };
  const included = i => !q.value.trim() || matchesText(data.features[i]);   // text filter applies; selection = share colouring

  function paintOf(cnt, n) {
    if (!n) return {color: 'rgba(0,0,0,0)', op: 0};
    if (selected) {
      let k = 0;
      if (selected === 'otherchains') { for (const [c, v] of cnt) if (c !== INDIE && !topSet.has(c.id)) k += v; }
      else for (const [c, v] of cnt) if (c.id === selected) k += v;
      const col = selected === 'indie' ? INDIE.color : selected === 'otherchains' ? OTHER.color : chains[selected].color;
      return {color: k ? mix('#f6efe6', col, Math.min(1, 0.25 + k / n * 1.5)) : '#efe9e1', op: Math.min(0.9, 0.45 + Math.log10(n) * 0.2)};
    }
    let L = null, bn = 0; for (const [c, k] of cnt) if (c !== INDIE && k > bn) { L = c; bn = k; }
    const c = !L ? SOLO : L.count >= NATIONAL ? L : OTHER;
    return {color: c.color, op: Math.min(0.88, 0.3 + Math.log10(n) * 0.28), leader: c};
  }

  function paintCounties() {
    const cnts = counties.map(() => new Map()), ns = new Uint32Array(counties.length), leaders = new Map();
    for (let i = 0; i < cidx.length; i++) {
      const c = county[i]; if (c === 65535 || !included(i)) continue;
      ns[c]++; cnts[c].set(cidx[i], (cnts[c].get(cidx[i]) || 0) + 1);
    }
    counties.forEach((f, i) => {
      const p = paintOf(cnts[i], ns[i]), top = [...cnts[i]].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([c, k]) => [c.id, k]);
      if (p.leader) leaders.set(p.leader, (leaders.get(p.leader) || 0) + 1);
      map.setFeatureState({source: 'agg-county', id: i}, {color: p.color, op: p.op, n: ns[i], top: JSON.stringify(top)});
    });
    return leaders;
  }

  const box = document.createElement('div'); box.id = 'aggbox';
  function legend(leaders) {
    if (selected) {
      const c = selected === 'indie' ? INDIE : selected === 'otherchains' ? OTHER : chains[selected];
      box.innerHTML = `<small>Share of <b>${esc(c.name)}</b> in each ${UNIT}</small><div class="ramp" style="background:linear-gradient(90deg,#efe9e1,${mix('#f6efe6', c.color, .25)},${c.color})"></div><small class="ends"><span>0%</span><span>50%+</span></small>`;
    } else box.innerHTML = `<small>Colour = most common chain in each ${UNIT} (independents ignored; purple = no chain at all) · fainter = fewer shops · zoom in for shops</small>` +
      [...[...leaders].filter(([c]) => c !== SOLO).sort((a, b) => b[1] - a[1]).slice(0, 10), ...[...leaders].filter(([c]) => c === SOLO)].map(([c]) => `<span class="lg"><i style="background:${c.color}"></i>${esc(c.name)}</span>`).join('');
  }

  function refresh() {
    if (!counties) return;
    const on = map.getZoom() < MAXZ;
    box.hidden = !on;
    if (!on) return;
    topSet = new Set(window.BAR_TOP || []);
    const key = [selected, q.value, selected === 'otherchains' ? [...topSet].join() : ''].join('|');
    if (key !== lastKey) { lastKey = key; legend(paintCounties()); }
  }

  async function init() {
    if (!CFG.counties) return;
    cidx = data.features.map(chainOf);
    const [gj, buf] = await Promise.all([fetch(CFG.counties).then(r => r.json()), fetch('county.bin').then(r => r.arrayBuffer())]);
    counties = gj.features; county = new Uint16Array(buf);
    map.addSource('agg-county', {type: 'geojson', data: gj});
    map.addLayer({id: 'agg-county', type: 'fill', source: 'agg-county', maxzoom: MAXZ, paint: {
      'fill-color': ['coalesce', ['feature-state', 'color'], 'rgba(0,0,0,0)'], 'fill-opacity': ['coalesce', ['feature-state', 'op'], 0]}}, 'boba-dot');
    map.addLayer({id: 'agg-county-line', type: 'line', source: 'agg-county', maxzoom: MAXZ, paint: {'line-color': '#fff', 'line-width': 0.4, 'line-opacity': 0.7}}, 'boba-dot');
    map.setLayerZoomRange('boba-dot', MAXZ, 12.5);
    map.on('click', 'agg-county', e => {
      const f = e.features[0], s = map.getFeatureState({source: 'agg-county', id: f.id}); if (!s.n) return;
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(`<div class="pop"><h3>${esc(f.properties.name)}</h3><div><b>${s.n}</b> ${CFG.noun}s</div>` +
        JSON.parse(s.top).map(([id, k]) => { const c = id === 'indie' ? INDIE : chains[id]; return `<div>${badgeHTML(c)} ${esc(c.name)}: ${k} (${Math.round(100 * k / s.n)}%)</div>`; }).join('') + `</div>`).addTo(map);
    });
    map.on('mouseenter', 'agg-county', () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', 'agg-county', () => map.getCanvas().style.cursor = '');
    map.getContainer().parentNode.append(box);
    map.on('moveend', refresh);
    refresh();
  }
  let timer = 0;
  const refreshSoon = () => { clearTimeout(timer); timer = setTimeout(refresh, 120); };
  return {init, refresh, refreshSoon};
})();
