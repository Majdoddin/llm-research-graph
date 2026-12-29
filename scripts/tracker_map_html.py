"""Interactive version of tracker_picture.py's picture: tracker-map.html, one self-contained file.
Same marks, lanes and arrows (the layout is imported from tracker_picture.py, not repeated here); clicking an
item shows its full text from the tracker, its links and its run-log mentions. No network access is needed.
PRIVATE: the output contains the full text of the tracker. The publishable one is tracker-picture.svg / .png.

Run:  python3 plan_index.py <data folder> && python3 tracker_map_html.py <data folder>      (needs graphviz: neato)
The data folder defaults to the current directory; tracker-map.html is written into it.

Text: the line ranges of plan-index.json. The index ends an entry at a blank line and at a line without
indentation, so it misses text that still belongs to the entry (an indented paragraph after a blank line, a
paragraph line that starts in column 0); full_range() below adds those lines, and the page marks them.
Links: those of links.yaml (the drawn ones), plus "(from R..)" in an item's own opening (from_items of the
index), `related`, `superseded_by` and links to write-up items (W..), which the picture does not draw."""
import datetime, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracker_picture as tp

T = tp.T.split('\n')                                       # the tracker's lines
OUT = os.path.join(tp.HERE, 'tracker-map.html')
drawable = set(tp.nodes)

# ---- text of the entries ------------------------------------------------------------------------------------
def full_range(a, b):                                      # 1-based, inclusive; b extended to the entry's real end
    while b < len(T):
        nxt = T[b]                                         # the line after line b
        if nxt.strip():
            if not nxt.startswith(' ') and re.match(r'- |#', nxt): break
            b += 1
        else:                                              # blank: the entry goes on only if indented text follows
            j = b
            while j < len(T) and not T[j].strip(): j += 1
            if j == len(T) or not T[j].startswith('  '): break
            b = j + 1
    return b

TAG = re.compile(r'\[(?:[A-Z][A-Za-z ]*? )(?:20\d\d-\d\d-\d\d)')          # "[Status update 2026-12-22", "[Missing ..."
INTERVAL = re.compile(r'\([^()\[\]]{1,40}\]|\[[^()\[\]]{1,40}\)')         # (1/4, 2/3] and [1/2, 2/3): not brackets
def parts(t):
    """[[kind, text], ...] whose texts concatenate to t; kind '' = plain, else the note's first word(s)."""
    masked = INTERVAL.sub(lambda m: ' ' * len(m.group()), t)
    tags, out, at = list(TAG.finditer(t)), [], 0
    for n, m in enumerate(tags):
        stop = tags[n + 1].start() if n + 1 < len(tags) else len(t)     # a note inside a note splits the outer one
        depth, end = 0, stop
        for p in range(m.start(), stop):
            depth += {'[': 1, ']': -1}.get(masked[p], 0)
            if depth == 0: end = p + 1; break
        if m.start() > at: out.append(['', t[at:m.start()]])
        out.append([m.group()[1:-11], t[m.start():end]])
        at = end
    if at < len(t): out.append(['', t[at:]])
    assert ''.join(x for _, x in out) == t
    return out

beyond = []
def entries(i):
    res = []
    for e in tp.idx[i]['entries']:
        a, b = e['lines']
        if not re.match(r'- %s(?!\d)' % i, T[a - 1]):
            sys.exit('tracker_map_html.py: line %d is not an entry of %s; run plan_index.py first' % (a, i))
        end = full_range(a, b)
        if end > b: beyond.append('%s: lines %d-%d' % (i, b + 1, end))
        res.append({'section': re.split(r' \[', e['section'] or '')[0], 'a': a, 'b': end, 'ib': b,
                    'parts': parts('\n'.join(T[a - 1:end]))})
    return sorted(res, key=lambda e: e['a'])

# ---- links --------------------------------------------------------------------------------------------------
KIND = {'from': ('Raised from', 'Gave rise to'), 'feeds': ('Fed by', 'Feeds'), 'blocked': ('Blocked by', 'Blocks'),
        'supersedes': ('Superseded by', 'Supersedes'), 'related': ('Related', 'Related')}     # (at the head, at the tail)
GROUPS = ['Blocked by', 'Blocks', 'Raised from', 'Gave rise to', 'Fed by', 'Feeds', 'Superseded by', 'Supersedes', 'Related']
drawn = set(tp.E_)
edges = dict.fromkeys(tp.E_)                               # (tail, head, kind), ordered, no repeats
for i in tp.nodes:
    for y in tp.idx[i].get('from_items', []): edges.setdefault((y, i, 'from'))
for i, a in tp.items.items():
    for y in tp.ids(a.get('from')):          edges.setdefault((y, i, 'from'))
    for y in tp.ids(a.get('feeds')):         edges.setdefault((i, y, 'feeds'))
    for y in tp.ids(a.get('blocked_by')):    edges.setdefault((y, i, 'blocked'))
    for y in tp.ids(a.get('supersedes')):    edges.setdefault((i, y, 'supersedes'))
    for y in tp.ids(a.get('superseded_by')): edges.setdefault((y, i, 'supersedes'))
    for y in tp.ids(a.get('related')):       edges.setdefault((i, y, 'related'))
links = {i: {} for i in tp.nodes}                          # item -> {(group, other): drawn?}
for a, b, k in edges:
    if a == b: continue
    if b in links: links[b].setdefault((KIND[k][0], a), (a, b, k) in drawn)
    if a in links: links[a].setdefault((KIND[k][1], b), (a, b, k) in drawn)
order = {i: n for n, i in enumerate(tp.nodes)}
def link_groups(i):
    res = []
    for g in GROUPS:
        m = sorted(((o, d) for (h, o), d in links[i].items() if h == g), key=lambda x: (order.get(x[0], 10**6), x[0]))
        if m: res.append([g, [[o, int(d), int(o in drawable)] for o, d in m]])
    return res

# ---- data ---------------------------------------------------------------------------------------------------
lane_no = {l: n for n, (l, _, _, _) in enumerate(tp.lane_y, 1)}
titles = tp.kb['lines']
data = {'order': tp.nodes, 'items': {},
        'style': {s: {'fill': f, 'stroke': c, 'label': lab} for s, (_, f, c, lab) in tp.STYLE.items()}}
for i in tp.nodes:
    r, a = tp.idx[i], tp.items.get(i, {})
    head = r.get('question') or r['entries'][0]['head']
    data['items'][i] = {
        'state': tp.state(i), 'stake': a.get('stake'),
        'lines': [[lane_no.get(l), titles.get(l, l)] for l in tp.ids(a.get('lines'))],
        'head': re.sub(r'^%s\b[.:]?\s*' % i, '', head),
        'entries': entries(i), 'links': link_groups(i),
        'log': [[m.get('date'), m['line'], m['excerpt']] for m in r['log_mentions']]}

# ---- picture ------------------------------------------------------------------------------------------------
svg = subprocess.run(['neato', '-n', '-Tsvg'], input='\n'.join(tp.o) + '\n', capture_output=True, text=True, check=True).stdout
svg = svg[svg.index('<svg'):]
size = [float(x) for x in re.search(r'viewBox="0\.00 0\.00 ([\d.]+) ([\d.]+)"', svg).groups()]
svg = re.sub(r'<svg [^>]*>', '<svg id="map" xmlns="http://www.w3.org/2000/svg"><g id="vp">', svg, count=1)
svg = svg.replace('</svg>', '</g></svg>')
svg = re.sub(r'<!--.*?-->\n?', '', svg, flags=re.S)
unesc = lambda s: s.replace('&#45;', '-').replace('&gt;', '>').replace('&amp;', '&')
found = {'node': [], 'edge': [], 'helper': 0}
def group(m):                                              # <title> would show as a browser tooltip: becomes data-*
    gid, cls, title = m.group(1), m.group(2), unesc(m.group(3))
    if cls == 'node' and title in drawable:
        found['node'].append(title)
        return '<g id="%s" class="node item" data-id="%s">' % (gid, title)
    a, _, b = title.partition('->')
    if cls == 'edge' and a in drawable and b in drawable:
        found['edge'].append((a, b))
        return '<g id="%s" class="edge link" data-a="%s" data-b="%s">' % (gid, a, b)
    found['helper'] += 1
    return '<g id="%s" class="%s helper">' % (gid, cls)
svg = re.sub(r'<g id="(\w+)" class="(node|edge)">\s*<title>(.*?)</title>', group, svg)
svg = re.sub(r'<title>.*?</title>\s*', '', svg)
if sorted(found['node']) != sorted(tp.nodes) or sorted(found['edge']) != sorted((a, b) for a, b, _ in tp.E_):
    sys.exit('tracker_map_html.py: the SVG does not hold exactly the items and links of the index')

# ---- page ---------------------------------------------------------------------------------------------------
PAGE = r'''<!DOCTYPE html>
<!-- PRIVATE. This file contains the full text of the research tracker (tracker.md). Do not publish it.
     The publishable picture, without any item text, is tracker-picture.svg / tracker-picture.png.
     Generated by scripts/tracker_map_html.py on @@DATE@@; do not edit by hand. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<link rel="icon" href="data:,">
<title>Research tracker map (private)</title>
<style>
:root { color-scheme: light; --ink: #0b0b0b; --soft: #52514e; --rule: #dcdbd8; --wash: #f6f5f3; --link: #1d4f91; }
* { box-sizing: border-box; }
html, body { height: 100%; margin: 0; }
body { display: flex; flex-direction: column; background: #fff; color: var(--ink);
       font: 14px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
header { flex: none; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 18px; padding: 8px 14px;
         border-bottom: 1px solid var(--rule); }
h1 { font-size: 16px; font-weight: 650; margin: 0; }
.counts { color: var(--soft); }
.private { color: #8f1d1e; }
.tools { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin-left: auto; }
.tools label { display: inline-flex; align-items: center; gap: 5px; cursor: pointer; }
#q { font: inherit; width: 230px; padding: 4px 8px; border: 1px solid #a9a7a2; border-radius: 4px; background: #fff; color: inherit; }
#count { color: var(--soft); min-width: 82px; text-align: right; font-variant-numeric: tabular-nums; }
button { font: inherit; color: inherit; background: #fff; border: 1px solid #a9a7a2; border-radius: 4px; padding: 3px 10px; cursor: pointer; }
button:hover { background: var(--wash); }
:focus-visible { outline: 2px solid var(--link); outline-offset: 1px; }
main { flex: 1; min-height: 0; display: flex; }
#stage { flex: 1; min-width: 0; position: relative; overflow: hidden; }
#map { position: absolute; inset: 0; width: 100%; height: 100%; display: block; cursor: grab; touch-action: none; user-select: none; -webkit-user-select: none; }
#map.drag { cursor: grabbing; }
#zoom { position: absolute; left: 12px; bottom: 12px; display: flex; gap: 4px; }
#zoom button { min-width: 32px; }
.item { cursor: pointer; }
#map.drag .item { cursor: grabbing; }
.helper, .link { pointer-events: none; }
.item, .link { transition: opacity .12s; }
.item.half { opacity: .5; }
.item.dim { opacity: .13; }
.link.dim { opacity: .08; }
.link.lit path { stroke-width: 2.2; }
.item:hover > :is(ellipse, polygon) { stroke: var(--ink); }
.item.sel > :is(ellipse, polygon) { stroke: var(--ink); stroke-width: 3px; vector-effect: non-scaling-stroke; }
#panel { flex: none; width: 38%; min-width: 320px; border-left: 1px solid var(--rule); display: flex; flex-direction: column; background: #fff; }
#panel[hidden] { display: none; }
.phead { flex: none; display: flex; align-items: center; gap: 10px; padding: 10px 18px; border-bottom: 1px solid var(--rule); }
.phead svg { display: block; }
.phead h2 { font-size: 20px; font-weight: 650; margin: 0; }
.phead .state { color: var(--soft); font-size: 15px; }
.phead button { margin-left: auto; }
#body { flex: 1; min-height: 0; overflow-y: auto; padding: 4px 18px 40px; font-size: 15px; line-height: 1.5; outline: none; }
#body h3 { font-size: 13px; font-weight: 650; color: var(--soft); margin: 18px 0 4px; }
#body p { margin: 0 0 3px; }
.links { display: grid; grid-template-columns: max-content 1fr; gap: 5px 14px; margin: 0; }
.links dt { color: var(--soft); }
.links dd { margin: 0; display: flex; flex-wrap: wrap; gap: 4px 6px; }
.chip { display: inline-block; padding: 0 7px; border: 1px solid; border-radius: 4px; color: var(--ink); text-decoration: none; font-size: 14px; }
a.chip:hover { text-decoration: underline; }
.chip.undrawn { border-style: dashed; }
.chip.dead { border-color: #a9a7a2; color: var(--soft); }
.hint { color: var(--soft); font-size: 13px; margin-top: 6px !important; }
.text { white-space: pre-wrap; overflow-wrap: anywhere; }
.sb { white-space: normal; }
.note { margin: 9px 0; padding: 5px 10px; border-left: 3px solid #a9a7a2; background: var(--wash); }
.note.checked { border-left-color: #0a7d1c; background: #eef8ef; }
.note.missing { border-left: 5px solid #fbb315; background: #fff1cc; }
.log { margin: 0; padding: 0; list-style: none; }
.log li { margin: 0 0 7px; overflow-wrap: anywhere; }
.log b { font-weight: 600; font-variant-numeric: tabular-nums; }
.log span { color: var(--soft); font-size: 13px; }
#tip { position: fixed; z-index: 5; max-width: 340px; padding: 6px 10px; background: #fff; border: 1px solid #a9a7a2; border-radius: 4px;
       box-shadow: 0 2px 8px rgba(0,0,0,.16); pointer-events: none; font-size: 13px; overflow-wrap: anywhere; }
#tip[hidden] { display: none; }
@media (max-width: 760px) { main { flex-direction: column; } #panel { width: 100%; height: 58%; border-left: 0; border-top: 1px solid var(--rule); } }
@media (prefers-reduced-motion: reduce) { .item, .link { transition: none; } }
</style>
</head>
<body>
<header>
  <h1>Research tracker map</h1>
  <span class="counts">@@COUNTS@@</span>
  <span class="private">Private: contains the full tracker text. To publish, use tracker-picture.svg or .png.</span>
  <div class="tools">
    <span id="count" aria-live="polite"></span>
    <input id="q" type="search" placeholder="Search id or text  ( / )" aria-label="Search items by id or text" autocomplete="off" spellcheck="false">
    <label><input type="checkbox" data-state="done" checked> closed</label>
    <label><input type="checkbox" data-state="open" checked> open</label>
    <label><input type="checkbox" data-state="paused" checked> paused</label>
  </div>
</header>
<main>
  <div id="stage">
@@SVG@@
    <div id="zoom"><button type="button" data-z="in" aria-label="Zoom in">+</button><button type="button" data-z="out" aria-label="Zoom out">&minus;</button><button type="button" data-z="fit">fit</button></div>
  </div>
  <aside id="panel" aria-label="Selected item" hidden>
    <div class="phead"><span id="mark"></span><h2 id="pid"></h2><span class="state" id="pstate"></span><button type="button" id="close" title="Esc">Close</button></div>
    <div id="body" tabindex="-1"></div>
  </aside>
</main>
<div id="tip" hidden></div>
<script type="application/json" id="data">@@DATA@@</script>
<script>
'use strict';
(function () {
  const $ = id => document.getElementById(id);
  const D = JSON.parse($('data').textContent), SIZE = @@SIZE@@;
  const map = $('map'), vp = $('vp'), stage = $('stage'), panel = $('panel'), body = $('body'), tip = $('tip'), q = $('q');
  const nodeEl = {}, center = {};
  const edges = [...map.querySelectorAll('.link')].map(el => ({ el, a: el.dataset.a, b: el.dataset.b }));
  const outer = $('graph0').transform.baseVal.consolidate().matrix;
  for (const g of map.querySelectorAll('.item')) {
    const b = g.getBBox();
    nodeEl[g.dataset.id] = g;
    center[g.dataset.id] = { x: outer.a * (b.x + b.width / 2) + outer.e, y: outer.d * (b.y + b.height / 2) + outer.f };
  }
  const el = (tag, cls, text) => {                         // every text goes in through textContent
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };

  // ---- view: pan and zoom
  const view = { x: 0, y: 0, k: 1 };
  let anim = 0;
  const apply = () => vp.setAttribute('transform', 'translate(' + view.x + ' ' + view.y + ') scale(' + view.k + ')');
  const fitScale = () => stage.clientWidth / SIZE[0];
  function fit() {
    cancelAnimationFrame(anim);
    view.k = fitScale(); view.x = 0;
    view.y = Math.max(0, (stage.clientHeight - SIZE[1] * view.k) / 2);
    apply();
  }
  function zoomAt(px, py, f) {
    cancelAnimationFrame(anim);
    const k = Math.min(10, Math.max(fitScale() * 0.5, view.k * f));
    view.x = px - (px - view.x) * k / view.k; view.y = py - (py - view.y) * k / view.k; view.k = k;
    apply();
  }
  function panTo(id, margin) {                             // moves only if the item is outside the inner part of the stage;
    // centres it, but not past the edge of the picture, and leaves a direction alone in which the picture fits
    const hold = (now, want, len, room) => len > room ? Math.min(0, Math.max(room - len, want)) : Math.min(room - len, Math.max(0, now));
    const w = stage.clientWidth, h = stage.clientHeight, sx = center[id].x * view.k + view.x, sy = center[id].y * view.k + view.y;
    if (sx >= w * margin && sx <= w * (1 - margin) && sy >= h * margin && sy <= h * (1 - margin)) return;
    const x0 = view.x, y0 = view.y, t0 = performance.now();
    const dx = hold(x0, x0 + w / 2 - sx, SIZE[0] * view.k, w) - x0, dy = hold(y0, y0 + h / 2 - sy, SIZE[1] * view.k, h) - y0;
    const ms = matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 260;
    cancelAnimationFrame(anim);
    const step = t => {
      const u = ms ? Math.min(1, Math.max(0, (t - t0) / ms)) : 1, e = u * (2 - u);
      view.x = x0 + dx * e; view.y = y0 + dy * e; apply();
      if (u < 1) anim = requestAnimationFrame(step);
    };
    if (ms) anim = requestAnimationFrame(step); else step(t0);
  }
  map.addEventListener('wheel', e => {
    e.preventDefault();
    const r = map.getBoundingClientRect(), d = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1);
    zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-d * (e.ctrlKey ? 0.01 : 0.0015)));
  }, { passive: false });
  let down = null, dragged = false;
  map.addEventListener('pointerdown', e => { if (e.button === 0) { down = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y }; dragged = false; } });
  map.addEventListener('pointermove', e => {
    if (down && !(e.buttons & 1)) endDrag();
    if (!down) return hover(e);
    const dx = e.clientX - down.x, dy = e.clientY - down.y;
    if (!dragged && Math.hypot(dx, dy) < 4) return;
    if (!dragged) { dragged = true; cancelAnimationFrame(anim); map.setPointerCapture(e.pointerId); map.classList.add('drag'); tip.hidden = true; }
    view.x = down.vx + dx; view.y = down.vy + dy; apply();
  });
  function endDrag() { down = null; map.classList.remove('drag'); }
  map.addEventListener('pointerup', endDrag);
  map.addEventListener('pointercancel', endDrag);
  map.addEventListener('pointerleave', () => { tip.hidden = true; });
  map.addEventListener('click', e => {
    if (dragged) { dragged = false; return; }
    const g = e.target.closest('.item');
    if (g) go(g.dataset.id); else clear();
  });
  $('zoom').addEventListener('click', e => {
    const z = e.target.dataset.z;
    if (z === 'fit') fit();
    else if (z) {                                          // about the selected item if it is in view, else the middle
      let x = stage.clientWidth / 2, y = stage.clientHeight / 2;
      if (sel) {
        const sx = center[sel].x * view.k + view.x, sy = center[sel].y * view.k + view.y;
        if (sx > 0 && sx < 2 * x && sy > 0 && sy < 2 * y) { x = sx; y = sy; }
      }
      zoomAt(x, y, z === 'in' ? 1.4 : 1 / 1.4);
    }
  });

  // ---- tooltip
  function hover(e) {
    const g = e.target.closest('.item');
    if (!g) { tip.hidden = true; return; }
    const id = g.dataset.id, h = D.items[id].head;
    if (tip.dataset.id !== id) {
      tip.dataset.id = id;
      tip.replaceChildren(el('b', '', id), ' ' + (h.length > 140 ? h.slice(0, 140).trimEnd() + '\u2026' : h));
    }
    tip.hidden = false;
    const w = tip.offsetWidth, ht = tip.offsetHeight;
    tip.style.left = Math.max(4, Math.min(e.clientX + 14, innerWidth - w - 4)) + 'px';
    tip.style.top = (e.clientY + 18 + ht > innerHeight ? e.clientY - ht - 10 : e.clientY + 18) + 'px';
  }

  // ---- what is lit: selection, search, state filter
  const norm = s => s.toLowerCase().replace(/\s+/g, ' ');  // so that a phrase is found across a line break
  const hay = {};
  for (const id of D.order) hay[id] = norm(id + ' ' + D.items[id].entries.map(e => e.parts.map(p => p[1]).join('')).join(' '));
  let sel = null, matches = null;
  const shown = {};
  for (const c of document.querySelectorAll('input[data-state]')) {
    shown[c.dataset.state] = c.checked;                    // a browser may restore an unchecked box on reload
    c.addEventListener('change', () => { shown[c.dataset.state] = c.checked; search(); });
  }
  function neighbours(id) {
    const s = new Set([id]);
    for (const g of D.items[id].links) for (const l of g[1]) s.add(l[0]);
    return s;
  }
  function paint() {
    const near = sel && neighbours(sel), full = {};
    for (const id of D.order) {
      const st = shown[D.items[id].state], m = !matches || matches.has(id), c = nodeEl[id].classList;
      full[id] = id === sel || (st && (near ? near.has(id) : m));
      const half = !full[id] && st && near && matches && m;  // a search hit outside the selection stays findable
      c.toggle('sel', id === sel); c.toggle('half', !!half); c.toggle('dim', !full[id] && !half);
    }
    for (const e of edges) {
      const at = e.a === sel || e.b === sel;
      e.el.classList.toggle('lit', !!sel && at);
      e.el.classList.toggle('dim', sel ? !(at && full[e.a] && full[e.b]) : !(full[e.a] && full[e.b]));
    }
  }
  function search() {
    const s = norm(q.value).trim();
    matches = s ? new Set(D.order.filter(id => shown[D.items[id].state] && hay[id].includes(s))) : null;
    $('count').textContent = matches ? matches.size + (matches.size === 1 ? ' match' : ' matches') : '';
    paint();
  }
  q.addEventListener('input', search);
  q.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || !matches || !matches.size) return;
    const exact = q.value.trim().toUpperCase();
    go(matches.has(exact) ? exact : D.order.find(id => matches.has(id)));
  });

  // ---- panel
  const SHAPE = { done: '<ellipse cx="15" cy="8" rx="14" ry="7"/>', open: '<rect x="1" y="1" width="28" height="14"/>',
                  paused: '<polygon points="8,1 22,1 29,8 22,15 8,15 1,8"/>' };
  function softBreaks(full) {                              // offsets of newlines that only wrap a paragraph in the source
    const s = new Set();
    let a = 0, p;
    while ((p = full.indexOf('\n', a)) >= 0) {
      if (p - a >= 80 && /^ *(?!\s|[-*+|] |\d+[.)] |\(\w{1,3}\) )\S/.test(full.slice(p + 1, p + 40))) s.add(p);
      a = p + 1;
    }
    return s;
  }
  function addText(box, text, offset, soft, trimStart, trimEnd) {
    // The text stays verbatim in the page. Line breaks that only wrap a paragraph, and white space next to a
    // note (which is a block of its own), sit in spans where white space collapses.
    let a = 0;
    const put = (from, to, cls) => { if (to > from) box.append(cls ? el('span', cls, text.slice(from, to)) : text.slice(from, to)); };
    const lead = trimStart ? text.length - text.trimStart().length : 0;
    const tail = trimEnd ? Math.max(lead, text.trimEnd().length) : text.length;
    put(0, lead, 'sb'); a = lead;
    for (let p = text.indexOf('\n', a); p >= 0 && p < tail; p = text.indexOf('\n', p + 1)) {
      if (!soft.has(offset + p)) continue;
      let end = p + 1;
      while (text[end] === ' ') end++;
      put(a, p); put(p, end, 'sb'); a = end;
    }
    put(a, tail); put(tail, text.length, 'sb');
  }
  function entryText(e) {
    const box = el('div', 'text'), full = e.parts.map(p => p[1]).join(''), soft = softBreaks(full);
    let at = 0;
    e.parts.forEach(([kind, text], n) => {
      if (!kind) addText(box, text, at, soft, n > 0, n + 1 < e.parts.length);
      else {
        const k = kind.toLowerCase(), note = el('div', 'note' + (k === 'missing' || k === 'checked' ? ' ' + k : ''));
        const t = kind.length + 12;                        // "[" + kind + " " + the ten characters of the date
        note.append(el('b', '', text.slice(0, t)));
        addText(note, text.slice(t), at + t, soft, false, false);
        box.append(note);
      }
      at += text.length;
    });
    return box;
  }
  function render(id) {
    const it = D.items[id], st = D.style[it.state], f = document.createDocumentFragment();
    $('mark').innerHTML = '<svg width="30" height="16" aria-hidden="true" fill="' + st.fill + '" stroke="' + st.stroke + '">' + SHAPE[it.state] + '</svg>';
    $('pid').textContent = id; $('pstate').textContent = st.label;
    f.append(el('h3', '', it.lines.length > 1 ? 'Research lines' : 'Research line'));
    if (!it.lines.length) f.append(el('p', '', 'None recorded in links.yaml.'));
    for (const [n, title] of it.lines) f.append(el('p', '', (n ? 'Line ' + n + ': ' : '') + title));
    if (it.stake) f.append(el('h3', '', 'Stake'), el('p', '', it.stake));
    f.append(el('h3', '', 'Links'));
    if (!it.links.length) f.append(el('p', '', 'None recorded.'));
    else {
      const dl = el('dl', 'links');
      let undrawn = false;
      for (const [group, list] of it.links) {
        const dd = el('dd');
        for (const [other, drawn, known] of list) {
          const c = el(known ? 'a' : 'span', 'chip' + (drawn ? '' : ' undrawn') + (known ? '' : ' dead'), other);
          if (known) {
            const s = D.style[D.items[other].state];
            c.href = '#' + other; c.style.background = s.fill; c.style.borderColor = s.stroke;
            c.title = s.label + ': ' + D.items[other].head.slice(0, 140);
          } else c.title = 'Not in the picture';
          if (!drawn) undrawn = true;
          dd.append(c);
        }
        dl.append(el('dt', '', group), dd);
      }
      f.append(dl);
      if (undrawn) f.append(el('p', 'hint', 'Dashed: a link the picture does not draw.'));
    }
    for (const e of it.entries) {
      f.append(el('h3', '', e.section + ', tracker ' + (e.a === e.b ? 'line ' + e.a : 'lines ' + e.a + '\u2013' + e.b)));
      if (e.b > e.ib) f.append(el('p', 'hint', 'plan-index.json ends this entry at line ' + e.ib + ', so the state above does not take the later lines into account.'));
      f.append(entryText(e));
    }
    if (it.log.length) {
      const ul = el('ul', 'log');
      for (const [date, line, text] of it.log) {
        const li = el('li');
        li.append(el('b', '', date || 'no date'), ' ', el('span', '', 'line ' + line), ' ', text + (text.length >= 120 ? '\u2026' : ''));
        ul.append(li);
      }
      f.append(el('h3', '', 'Run-log mentions'), ul);
    }
    body.replaceChildren(f);
    body.scrollTop = 0;
  }

  // ---- selection; the URL hash is the single source, so links, back and forward all work
  function select(id, margin) {
    sel = id;
    render(id); panel.hidden = false; tip.hidden = true;
    paint();
    panTo(id, margin);
    body.focus({ preventScroll: true });
  }
  function clear() {
    if (!sel) return;
    sel = null; panel.hidden = true;
    if (location.hash) location.hash = '';
    paint();
  }
  function go(id, replace) {
    if (id === sel) { panTo(id, 0.04); body.focus({ preventScroll: true }); return; }
    if (replace) location.replace('#' + id); else location.hash = id;
    if (sel !== id) select(id, 0.04);                       // at once; the hashchange event then finds nothing to do
  }
  function fromHash() {
    const id = location.hash.slice(1).toUpperCase();
    if (id === (sel || '')) return;
    if (nodeEl[id]) select(id, 0.15); else clear();
  }
  addEventListener('hashchange', fromHash);
  $('close').addEventListener('click', clear);
  addEventListener('keydown', e => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const typing = e.target === q;
    if (e.key === 'Escape') {
      if (typing && q.value) { q.value = ''; search(); e.preventDefault(); }
      else if (sel) clear();
      else if (q.value) { q.value = ''; search(); }
    } else if (typing) return;
    else if (e.key === '/') { e.preventDefault(); q.focus(); q.select(); }
    else if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && sel) {
      e.preventDefault();
      const n = D.order[D.order.indexOf(sel) + (e.key === 'ArrowLeft' ? -1 : 1)];
      if (n) go(n, true);
    }
  });

  let touched = false;                                     // until the first pan or zoom, a resize keeps the picture fitted
  for (const t of ['wheel', 'pointerdown']) map.addEventListener(t, () => { touched = true; }, { passive: true });
  addEventListener('resize', () => { if (!touched && !sel) fit(); });
  fit(); search(); fromHash();
})();
</script>
</body>
</html>
'''
js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<!--', '\\u003c!--').replace('</', '<\\/')
n = tp.cnt
fill = {'DATE': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), 'SVG': svg.strip(), 'DATA': js, 'SIZE': json.dumps(size)}
fill['COUNTS'] = '%d items: %d closed, %d open, %d paused. %d drawn links. Generated %s.' % (
    len(tp.nodes), n['done'], n['open'], n['paused'], len(tp.E_), fill['DATE'])
page = re.sub(r'@@([A-Z]+)@@', lambda m: fill[m.group(1)], PAGE)      # one pass: the filled-in text is never scanned
open(OUT, 'w', encoding='utf-8').write(page)
print('%s: %d bytes; %d clickable items, %d drawn links, %d helper groups' % (
    OUT, len(page.encode()), len(found['node']), len(found['edge']), found['helper']))
if beyond: print('text beyond the ranges of plan-index.json, added: ' + '; '.join(beyond))
