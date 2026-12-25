// Region view for low zooms (combined map only): each region (US county, Japanese municipality, French département…) coloured by its
// most common chain, or by the share of the chain selected in the bar. Each country's dots take over from its aggMaxZoom; below
// CFG.worldMaxZoom whole countries are coloured instead of regions, and every other country (world.json) at country level throughout.
// Colours come from precomputed counts (CC/regions.json, loaded by app.js as each country comes into view; country totals from
// countries.geojson), so the text filter can only match chain names here. Region shapes are vector tiles (regions.pmtiles, feature
// id = region id), coloured with feature state.
// Uses app.js globals: map, CH, CHI, chains, chainText, qText, selected, INDIE, CFG, CCS, WORLDZ, DOTS, COUNTRIES_GJ, esc, badgeHTML, log, fetchLogged.
const AGG = (() => {
  const zOf = c => c.aggMaxZoom;
  // Every other country (CFG.world): country level only, from per-country chain counts precomputed by build_world.py.
  // Stays visible (fading out) up to WORLD_MAXZ since there is nothing finer to switch to.
  const WORLD_MAXZ = 8, WORLD_MIN = 3;   // a country's leader needs at least WORLD_MIN shops there
  const NATIONAL = 100;                 // chains with >= this many places get their own colour as "leader"
  const OTHER = {id: 'otherchains', name: 'Other chain', color: '#9a948e'};
  const SOLO = {id: 'indieonly', name: 'Only independents', color: CFG.indieRegionColor || '#a48bbf'};   // distinct from the beige basemap
  const RL = 'regions';   // source layer in regions.pmtiles
  let world, worldBox = [], lastKey = '', topSet = new Set(), countryLeader = [], worldLeader = [], ready = false;
  const hex2rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, t) => { const A = hex2rgb(a), B = hex2rgb(b); return 'rgb(' + A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(',') + ')'; };
  const PRE = CFG.world ? fetchLogged(CFG.world, 'json') : Promise.resolve(null);   // start downloading straight away

  function paintOf(cnt, n, countryLevel) {   // cnt: [[chain, count], ...]; country level: any chain can lead (no NATIONAL threshold), if it has >= WORLD_MIN shops
    if (!n) return {color: 'rgba(0,0,0,0)', op: 0};
    if (selected) {
      let k = 0;
      if (selected === 'otherchains') { for (const [c, v] of cnt) if (c !== INDIE && !topSet.has(c.id)) k += v; }
      else for (const [c, v] of cnt) if (c.id === selected) k += v;
      const col = selected === 'indie' ? INDIE.color : selected === 'otherchains' ? OTHER.color : chains[selected].color;
      return {color: k ? mix('#f6efe6', col, Math.min(1, 0.25 + k / n * 1.5)) : '#efe9e1', op: Math.min(0.9, 0.45 + Math.log10(n) * 0.2)};
    }
    let L = null, bn = 0; for (const [c, k] of cnt) if (c !== INDIE && k > bn) { L = c; bn = k; }
    const c = countryLevel ? (L && bn >= WORLD_MIN ? L : SOLO) : !L ? SOLO : L.count >= NATIONAL ? L : OTHER;
    return {color: c.color, op: Math.min(0.88, 0.3 + Math.log10(n) * 0.28), leader: c};
  }
  function paintUnit(target, cnt, countryLevel) {   // target: {source, id[, sourceLayer]}; returns the leader
    let n = 0; for (const [, k] of cnt) n += k;
    const p = paintOf(cnt, n, countryLevel), top = [...cnt].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([c, k]) => [c.id, k]);
    map.setFeatureState(target, {color: p.color, op: p.op, n, top: JSON.stringify(top)});
    return p.leader;
  }
  // flat [chain index, count, ...] -> [[chain, count], ...] that pass the text filter
  function filtered(pc, pk, from, to) {
    const out = [];
    for (let t = from; t < to; t++) if (!chainText || chainText[pc[t]]) out.push([CH[pc[t]], pk[t]]);
    return out;
  }
  function paintCountry(c) {   // one country's regions, once its regions.json is in
    if (!ready || !c.regs) return;
    const {start, m, off, pc, pk} = c.regs;
    c.leaders = new Array(m);
    for (let r = 0; r < m; r++) c.leaders[r] = paintUnit({source: 'agg-county', sourceLayer: RL, id: start + r}, filtered(pc, pk, off[r], off[r + 1]));
  }
  function paintAll() {
    for (const c of CCS) paintCountry(c);
    countryLeader = CCS.map((c, k) => {
      const pc = c.counts.filter((_, t) => t % 2 === 0), pk = c.counts.filter((_, t) => t % 2 === 1);
      return paintUnit({source: 'agg-country', id: k}, filtered(pc, pk, 0, pc.length), true);
    });
    if (world) {   // precomputed counts; a text filter can only match chain names here (no individual shops)
      worldLeader = world.features.map((f, i) => {
        const cnt = [];
        for (const [id, k] of f.properties.counts) {
          const c = id === 'indie' ? INDIE : chains[id];
          if (!c || (qText && !(chainText[CHI[id]] || (!CHI[id] && c.name.toLowerCase().includes(qText))))) continue;
          cnt.push([c, k]);
        }
        return paintUnit({source: 'agg-world', id: i}, cnt, true);
      });
    }
  }

  const box = document.createElement('div'); box.id = 'aggbox';
  function legend(unit, leaderList) {
    const leaders = new Map(); for (const c of leaderList) if (c) leaders.set(c, (leaders.get(c) || 0) + 1);
    if (selected) {
      const c = selected === 'indie' ? INDIE : selected === 'otherchains' ? OTHER : chains[selected];
      box.innerHTML = `<small>Share of <b>${esc(c.name)}</b> in each ${unit}</small><div class="ramp" style="background:linear-gradient(90deg,#efe9e1,${mix('#f6efe6', c.color, .25)},${c.color})"></div><small class="ends"><span>0%</span><span>50%+</span></small>`;
    } else box.innerHTML = `<small>Colour = most common chain in each ${unit} (independents ignored; purple = no chain${unit === 'country' ? ` with ${WORLD_MIN}+ shops` : ' at all'}) · fainter = fewer shops · zoom in for ${unit === 'country' ? `regions (${CCS.map(c => c.short).join(', ')})` : 'shops'}${qText ? ' · the filter only matches chain names until you zoom in to shops' : ''}</small>` +
      [...[...leaders].filter(([c]) => c !== SOLO).sort((a, b) => b[1] - a[1]).slice(0, 10), ...[...leaders].filter(([c]) => c === SOLO)].map(([c]) => `<span class="lg"><i style="background:${c.color}"></i>${esc(c.name)}</span>`).join('');
  }

  function refresh() {
    if (!ready) return;
    const z = map.getZoom(), inView = window.CC_IN_VIEW || [];
    const isWorld = z < WORLDZ;
    // detailed countries in view that are still showing regions at this zoom
    const shown = isWorld ? [] : inView.filter(c => z < zOf(c));
    const on = isWorld || shown.length > 0 || (world && z < WORLD_MAXZ);
    box.hidden = !on;
    if (!on) return;
    topSet = new Set(window.BAR_TOP || []);
    const key = [selected, qText, selected === 'otherchains' ? [...topSet].join() : ''].join('|');
    if (key !== lastKey) { lastKey = key; const t = performance.now(); paintAll(); if (!refresh.done) { refresh.done = true; log(`regions coloured (${Math.round(performance.now() - t)} ms)`); } }
    // leaders of the world countries in view (by bounding box), plus the detailed countries (world zoom) or their regions
    const b = map.getBounds(), W = b.getWest(), E = b.getEast(), S = b.getSouth(), N = b.getNorth();
    const inBox = ([w, s, e, n]) => s <= N && n >= S && (E - W >= 360 || [-360, 0, 360].some(o => w + o <= E && e + o >= W));
    const wl = z < WORLD_MAXZ ? worldLeader.filter((_, i) => inBox(worldBox[i])) : [];
    if (isWorld) return legend('country', [...countryLeader.filter((_, k) => inView.includes(CCS[k])), ...wl]);
    if (!shown.length) return legend('country', wl);
    const nouns = new Set(shown.map(c => c.regionNoun));
    const unit = nouns.size === 1 ? [...nouns][0] : 'region';
    legend(wl.length ? `${unit} (other countries: each country)` : unit, [...shown.flatMap(c => c.leaders || []), ...wl]);
  }

  function addUnitLayers(source, id, opts, fadeFrom, before = DOTS[0].id) {
    const op = ['coalesce', ['feature-state', 'op'], 0], sl = opts['source-layer'];
    map.addLayer({id, type: 'fill', source, ...opts, paint: {
      'fill-color': ['coalesce', ['feature-state', 'color'], 'rgba(0,0,0,0)'],
      'fill-opacity': fadeFrom ? ['interpolate', ['linear'], ['zoom'], fadeFrom, op, opts.maxzoom, 0] : op}}, before);
    map.addLayer({id: id + '-line', type: 'line', source, ...opts, paint: {'line-color': '#fff', 'line-width': 0.4, 'line-opacity': 0.7}}, before);
    map.on('click', id, e => {
      const f = e.features[0], s = map.getFeatureState({source, id: f.id, ...(sl ? {sourceLayer: sl} : {})}); if (!s.n) return;
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(`<div class="pop"><h3>${esc(f.properties.name)}</h3><div><b>${s.n.toLocaleString()}</b> ${CFG.noun}s</div>` +
        JSON.parse(s.top).map(([id, k]) => { const c = id === 'indie' ? INDIE : chains[id]; return `<div>${badgeHTML(c)} ${esc(c.name)}: ${k.toLocaleString()} (${Math.round(100 * k / s.n)}%)</div>`; }).join('') + `</div>`).addTo(map);
    });
    map.on('mouseenter', id, () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', id, () => map.getCanvas().style.cursor = '');
  }

  async function addWorld() {   // the other countries, whenever world.json arrives: the regions don't wait for it
    const wj = await PRE;
    if (wj) {
      for (const c of wj.chains) if (!chains[c.id]) chains[c.id] = c;
      world = wj.countries;
      worldBox = world.features.map(f => {   // [w, s, e, n] for the legend's "in view" test
        let w = 180, s = 90, e = -180, n = -90;
        const walk = a => typeof a[0] === 'number' ? (w = Math.min(w, a[0]), e = Math.max(e, a[0]), s = Math.min(s, a[1]), n = Math.max(n, a[1])) : a.forEach(walk);
        walk(f.geometry.coordinates); return [w, s, e, n];
      });
      // under everything else, so the detailed countries draw on top
      map.addSource('agg-world', {type: 'geojson', data: world});
      addUnitLayers('agg-world', 'agg-world', {maxzoom: WORLD_MAXZ}, 5, 'agg-country');
      lastKey = null; refresh();
    }
  }

  async function init() {
    if (!CCS || !CFG.regions) return;
    // the detailed countries' outlines, without the per-country data the page keeps elsewhere
    map.addSource('agg-country', {type: 'geojson', data: {type: 'FeatureCollection', features: COUNTRIES_GJ.features.map(f =>
      ({type: 'Feature', id: f.id, properties: {cc: f.properties.cc, name: f.properties.name}, geometry: f.geometry}))}});
    addUnitLayers('agg-country', 'agg-country', {maxzoom: WORLDZ});
    map.addSource('agg-county', {type: 'vector', url: 'pmtiles://' + tileURL(CFG.regions), attribution: ''});
    for (const c of CCS) addUnitLayers('agg-county', 'agg-county-' + c.cc, {'source-layer': RL, minzoom: WORLDZ, maxzoom: zOf(c), filter: ['==', ['get', 'cc'], c.cc]});
    for (const d of DOTS) map.setLayerZoomRange(d.id, d.minzoom, 12.5);
    map.getContainer().parentNode.append(box);
    ready = true;
    map.on('moveend', refresh);
    refresh();
    addWorld().catch(err => console.warn('world.json failed:', err));
    map.once('idle', () => loadDone('map idle (colours on screen)'));
  }
  let timer = 0;
  const refreshSoon = () => { clearTimeout(timer); timer = setTimeout(refresh, 120); };
  return {init, refresh, refreshSoon, paintCountry};
})();
