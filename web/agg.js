// Region view for low zooms (big maps only): each region (US county, Japanese municipality, French département) coloured by its most common chain,
// or by the share of the chain selected in the bar. Dots/badges take over from MAXZ.
// Combined map (CFG.countries): each country has its own MAXZ, and below CFG.worldMaxZoom whole countries are coloured instead of regions.
// Uses app.js globals: map, data, chains, selected, INDIE, chainOf, matchesText, q, CFG, CCS, DOTS, esc, badgeHTML.
const AGG = (() => {
  const MAXZ = CFG.aggMaxZoom || 5;     // regions below this zoom, dots above
  const WORLDZ = CCS ? CFG.worldMaxZoom || 0 : 0;   // whole countries below this zoom
  const zOf = c => c.aggMaxZoom || MAXZ;
  // Every other country (CFG.world): country level only, from per-country chain counts precomputed by build_world.py.
  // Stays visible (fading out) up to WORLD_MAXZ since there is nothing finer to switch to.
  const WORLD_MAXZ = 8, WORLD_MIN = 3;   // a country's leader needs at least WORLD_MIN shops there
  const NATIONAL = 100;                 // chains with >= this many places get their own colour as "leader"
  const OTHER = {id: 'otherchains', name: 'Other chain', color: '#9a948e'};
  const SOLO = {id: 'indieonly', name: 'Only independents', color: CFG.indieRegionColor || '#a48bbf'};   // distinct from the beige basemap
  let cidx, county, counties, countryOf, world, worldBox = [], lastKey = '', topSet = new Set(), regionLeader = [], countryLeader = [], worldLeader = [];
  const hex2rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, t) => { const A = hex2rgb(a), B = hex2rgb(b); return 'rgb(' + A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(',') + ')'; };
  // start downloading the region shapes straight away, alongside points.bin/names.json, instead of after the map has loaded
  const PRE = CFG.counties ? Promise.all([fetchLogged(CFG.counties, 'json'), fetchLogged('county.bin', 'arrayBuffer'),
    CFG.countriesGeo ? fetchLogged(CFG.countriesGeo, 'json') : null, CFG.world ? fetchLogged(CFG.world, 'json') : null]) : null;
  const included = i => !q.value.trim() || matchesText(data.features[i]);   // text filter applies; selection = share colouring

  function paintOf(cnt, n, countryLevel) {   // country level: any chain can lead (no NATIONAL threshold), if it has >= WORLD_MIN shops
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

  function paintUnits(source, cnts, ns, countryLevel) {
    return cnts.map((cnt, i) => {
      const p = paintOf(cnt, ns[i], countryLevel), top = [...cnt].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([c, k]) => [c.id, k]);
      map.setFeatureState({source, id: i}, {color: p.color, op: p.op, n: ns[i], top: JSON.stringify(top)});
      return p.leader;
    });
  }

  function paintAll() {
    const cnts = counties.map(() => new Map()), ns = new Uint32Array(counties.length);
    const ccnts = CCS ? CCS.map(() => new Map()) : [], cns = new Uint32Array(ccnts.length);
    for (let i = 0; i < cidx.length; i++) {
      if (!included(i)) continue;
      if (CCS) { const k = countryOf[i]; cns[k]++; ccnts[k].set(cidx[i], (ccnts[k].get(cidx[i]) || 0) + 1); }
      const c = county[i]; if (c === 65535) continue;
      ns[c]++; cnts[c].set(cidx[i], (cnts[c].get(cidx[i]) || 0) + 1);
    }
    regionLeader = paintUnits('agg-county', cnts, ns);
    if (CCS) countryLeader = paintUnits('agg-country', ccnts, cns, true);
    if (world) {   // precomputed counts; a text filter can only match chain names here (no individual shops)
      const s = q.value.trim().toLowerCase(), wc = [], wn = [];
      for (const f of world.features) {
        const m = new Map(); let n = 0;
        for (const [id, k] of f.properties.counts) {
          const c = id === 'indie' ? INDIE : chains[id];
          if (!c || (s && (c === INDIE || !c.name.toLowerCase().includes(s)))) continue;
          m.set(c, k); n += k;
        }
        wc.push(m); wn.push(n);
      }
      worldLeader = paintUnits('agg-world', wc, wn, true);
    }
  }

  const box = document.createElement('div'); box.id = 'aggbox';
  function legend(unit, leaderList) {
    const leaders = new Map(); for (const c of leaderList) if (c) leaders.set(c, (leaders.get(c) || 0) + 1);
    if (selected) {
      const c = selected === 'indie' ? INDIE : selected === 'otherchains' ? OTHER : chains[selected];
      box.innerHTML = `<small>Share of <b>${esc(c.name)}</b> in each ${unit}</small><div class="ramp" style="background:linear-gradient(90deg,#efe9e1,${mix('#f6efe6', c.color, .25)},${c.color})"></div><small class="ends"><span>0%</span><span>50%+</span></small>`;
    } else box.innerHTML = `<small>Colour = most common chain in each ${unit} (independents ignored; purple = no chain${unit === 'country' ? ` with ${WORLD_MIN}+ shops` : ' at all'}) · fainter = fewer shops · zoom in for ${unit === 'country' ? (CCS ? `regions (${CCS.map(c => c.short).join(', ')})` : 'regions') : 'shops'}</small>` +
      [...[...leaders].filter(([c]) => c !== SOLO).sort((a, b) => b[1] - a[1]).slice(0, 10), ...[...leaders].filter(([c]) => c === SOLO)].map(([c]) => `<span class="lg"><i style="background:${c.color}"></i>${esc(c.name)}</span>`).join('');
  }

  function refresh() {
    if (!counties) return;
    const z = map.getZoom(), inView = CCS ? (window.CC_IN_VIEW || []) : [];
    const isWorld = z < WORLDZ;
    // regions of the detailed countries in view that are still showing regions at this zoom
    const shown = new Set(CCS && !isWorld ? inView.filter(c => z < zOf(c)).map(c => c.cc) : []);
    const on = isWorld || shown.size > 0 || (world && z < WORLD_MAXZ) || (!CCS && z < MAXZ);
    box.hidden = !on;
    if (!on) return;
    topSet = new Set(window.BAR_TOP || []);
    const key = [selected, q.value, selected === 'otherchains' ? [...topSet].join() : ''].join('|');
    if (key !== lastKey) { lastKey = key; const t = performance.now(); paintAll(); if (!refresh.done) { refresh.done = true; log(`regions coloured (${Math.round(performance.now() - t)} ms)`); } }
    if (!CCS) return legend(CFG.regionNoun || 'county', regionLeader);
    // leaders of the world countries in view (by bounding box), plus the detailed countries (world zoom) or their regions
    const b = map.getBounds(), W = b.getWest(), E = b.getEast(), S = b.getSouth(), N = b.getNorth();
    const inBox = ([w, s, e, n]) => s <= N && n >= S && (E - W >= 360 || [-360, 0, 360].some(o => w + o <= E && e + o >= W));
    const wl = z < WORLD_MAXZ ? worldLeader.filter((_, i) => inBox(worldBox[i])) : [];
    if (isWorld) return legend('country', [...countryLeader.filter((_, i) => inView.some(c => c.cc === CCS[i].cc)), ...wl]);
    if (!shown.size) return legend('country', wl);
    const nouns = new Set(CCS.filter(c => shown.has(c.cc)).map(c => c.regionNoun));
    const unit = nouns.size === 1 ? [...nouns][0] : 'region';
    legend(wl.length ? `${unit} (other countries: each country)` : unit, [...regionLeader.filter((_, i) => shown.has(counties[i].properties.cc)), ...wl]);
  }

  function addUnitLayers(source, id, opts, fadeFrom) {
    const op = ['coalesce', ['feature-state', 'op'], 0];
    map.addLayer({id, type: 'fill', source, ...opts, paint: {
      'fill-color': ['coalesce', ['feature-state', 'color'], 'rgba(0,0,0,0)'],
      'fill-opacity': fadeFrom ? ['interpolate', ['linear'], ['zoom'], fadeFrom, op, opts.maxzoom, 0] : op}}, DOTS[0].id);
    map.addLayer({id: id + '-line', type: 'line', source, ...opts, paint: {'line-color': '#fff', 'line-width': 0.4, 'line-opacity': 0.7}}, DOTS[0].id);
    map.on('click', id, e => {
      const f = e.features[0], s = map.getFeatureState({source, id: f.id}); if (!s.n) return;
      new maplibregl.Popup().setLngLat(e.lngLat).setHTML(`<div class="pop"><h3>${esc(f.properties.name)}</h3><div><b>${s.n.toLocaleString()}</b> ${CFG.noun}s</div>` +
        JSON.parse(s.top).map(([id, k]) => { const c = id === 'indie' ? INDIE : chains[id]; return `<div>${badgeHTML(c)} ${esc(c.name)}: ${k.toLocaleString()} (${Math.round(100 * k / s.n)}%)</div>`; }).join('') + `</div>`).addTo(map);
    });
    map.on('mouseenter', id, () => map.getCanvas().style.cursor = 'pointer');
    map.on('mouseleave', id, () => map.getCanvas().style.cursor = '');
  }

  async function init() {
    if (!CFG.counties) return;
    cidx = data.features.map(chainOf);
    const [gj, buf, cgj, wj] = await PRE;
    if (wj) {
      for (const c of wj.chains) if (!chains[c.id]) chains[c.id] = c;
      world = wj.countries;
      worldBox = world.features.map(f => {   // [w, s, e, n] for the legend's "in view" test
        let w = 180, s = 90, e = -180, n = -90;
        const walk = a => typeof a[0] === 'number' ? (w = Math.min(w, a[0]), e = Math.max(e, a[0]), s = Math.min(s, a[1]), n = Math.max(n, a[1])) : a.forEach(walk);
        walk(f.geometry.coordinates); return [w, s, e, n];
      });
    }
    counties = gj.features; county = new Uint16Array(buf);
    map.addSource('agg-county', {type: 'geojson', data: gj});
    const onData = e => { if (e.sourceId === 'agg-county' && map.isSourceLoaded('agg-county')) { map.off('sourcedata', onData); log('region shapes processed by map'); } };
    map.on('sourcedata', onData);
    if (world) {   // under everything else, so the detailed countries draw on top
      map.addSource('agg-world', {type: 'geojson', data: world});
      addUnitLayers('agg-world', 'agg-world', {maxzoom: WORLD_MAXZ}, 5);
    }
    if (CCS) {
      countryOf = new Uint8Array(cidx.length); CCS.forEach((c, k) => countryOf.fill(k, c.start, c.end));
      map.addSource('agg-country', {type: 'geojson', data: cgj});
      addUnitLayers('agg-country', 'agg-country', {maxzoom: WORLDZ});
      for (const c of CCS) addUnitLayers('agg-county', 'agg-county-' + c.cc, {minzoom: WORLDZ, maxzoom: zOf(c), filter: ['==', ['get', 'cc'], c.cc]});
    } else addUnitLayers('agg-county', 'agg-county', {maxzoom: MAXZ});
    for (const d of DOTS) map.setLayerZoomRange(d.id, d.minzoom || MAXZ, 12.5);
    map.getContainer().parentNode.append(box);
    map.on('moveend', refresh);
    refresh();
    map.once('idle', () => log('map idle (colours on screen)'));
  }
  let timer = 0;
  const refreshSoon = () => { clearTimeout(timer); timer = setTimeout(refresh, 120); };
  return {init, refresh, refreshSoon};
})();
