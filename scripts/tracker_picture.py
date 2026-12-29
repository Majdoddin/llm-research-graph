"""Picture of the tracker without any item text: item numbers, state (colour + shape), typed arrows.
Usage: python3 tracker_picture.py [data folder]      (default: the current directory)
Layout: left to right by item number (items are numbered in the order they were raised, so this is time),
one lane per research line. Each lane is labelled with its number, a short description and its item count;
the description is the line's title in links.yaml up to the first ':' or ' (' . Set TRACKER_PICTURE_NAMES=0 to
print numbers only (a picture that reveals no subjects). Reads plan-index.json, links.yaml and
tracker.md (for the dates at the head of entries); writes tracker-picture.dot / .svg / .png beside them.
Needs graphviz (neato). Run plan_index.py first.
State: from the status words. RUNNING is drawn as open (the word goes stale easily, and whether something
runs is not a property a picture should assert)."""
import datetime, json, re, subprocess, sys, os, yaml, collections, textwrap
HERE = os.path.abspath(next((a for a in sys.argv[1:] if not a.startswith('-')), '.'))       # the data folder
idx = {r['id']: r for r in json.load(open(os.path.join(HERE, 'plan-index.json')))}
kb = yaml.safe_load(open(os.path.join(HERE, 'links.yaml')))
items = kb.get('items') or {}
OPENW = re.compile(r'\b(OPEN|RUNNING|PAUSED|not started|awaiting|queued)\b|^open\b|running')
def state(i):
    r = idx[i]; s = (r.get('status_update') or {}).get('text') or r['own_status'] or ''
    if re.search(r'\bPAUSED\b', s): return 'paused'
    return 'open' if OPENW.search(s) else 'done'
STYLE = {'done':   ('ellipse', '#bfe6c4', '#0a7d1c', 'closed'),      # state = colour AND shape
         'open':   ('box',     '#fbb315', '#8a5a00', 'open'),
         'paused': ('hexagon', '#f18a59', '#8f3f17', 'paused')}
INK, SOFT = '#0b0b0b', '#52514e'
def ids(v): return [v] if isinstance(v, str) else list(v or [])
num = lambda i: int(re.sub(r'\D', '', i) or 0)
nodes = sorted((i for i in idx if re.fullmatch(r'[RS]\d+', i)), key=lambda i: (num(i) if i[0] == 'R' else num(i) - 6, i))
xnum = {i: (num(i) if i[0] == 'R' else num(i) - 6) for i in nodes}        # S1..S5 sit before R1
line_of = {i: (ids(items.get(i, {}).get('lines')) or ['~'])[0] for i in nodes}
lanes = sorted(set(line_of.values()), key=lambda l: (l == '~', min(xnum[i] for i in nodes if line_of[i] == l)))
# dates for the time axis: head date of the entry, else the first run-log mention
T = open(os.path.join(HERE, 'tracker.md')).read()
date = {}
for m in re.finditer(r'^- (R\d+) \((20\d\d-\d\d-\d\d)', T, re.M): date.setdefault(m.group(1), m.group(2))
for i in nodes:
    d = [x['date'] for x in idx[i].get('log_mentions', []) if x.get('date')]
    if i not in date and d: date[i] = min(d)
def day(s, month='%B'): d = datetime.date.fromisoformat(s); return '%d %s' % (d.day, d.strftime(month))
seen = sorted(set(date.values()) | {x['date'] for i in nodes for x in idx[i].get('log_mentions', []) if x.get('date')}
              | {idx[i]['status_update']['date'] for i in nodes if idx[i].get('status_update')})
span = ''                                                 # first and last date of the items, for the title
if seen:
    a, b = seen[0], seen[-1]
    span = ', ' + (day(a) + (' ' + a[:4] if a[:4] != b[:4] else '') + ' to ' if a != b else '') + day(b) + ' ' + b[:4]
E_ = []
for i, a in items.items():
    if i not in line_of: continue
    for y in ids(a.get('from')):       E_.append((y, i, 'from'))
    for x in ids(a.get('feeds')):      E_.append((i, x, 'feeds'))
    for y in ids(a.get('blocked_by')): E_.append((y, i, 'blocked'))
    for y in ids(a.get('supersedes')): E_.append((i, y, 'supersedes'))
E_ = [(a, b, k) for a, b, k in dict.fromkeys(E_) if a in line_of and b in line_of and a != b]
ES = {'from': 'color="#a8a8a8", penwidth=0.7, arrowsize=0.45',
      'feeds': 'color="#0b0b0b", penwidth=1.1, arrowsize=0.55',
      'blocked': 'color="#dc3c3d", penwidth=1.6, style=dashed, arrowsize=0.65',
      'supersedes': 'color="#4a3aa7", penwidth=1.4, style=dotted, arrowsize=0.55'}
DX, NW, NH, ROW, GAP = 10.0, 30, 15, 21, 30                # points
NAMES = os.environ.get('TRACKER_PICTURE_NAMES', '1') != '0'
def short(l):                                             # a few words: the title up to the first ':' or ' ('
    return re.split(r':| \(', str(kb.get('lines', {}).get(l, l)), maxsplit=1)[0].strip()
desc = {l: (textwrap.wrap(short(l), 30)[:3] if NAMES and l != '~' else []) for l in lanes}
X0 = 215 if any(desc.values()) else 120
LH = 12.6                                                 # label line height
pos, y, lane_y = {}, 0.0, []
for l in lanes:
    rows = []                                             # last x used in each sub-row
    mem = [i for i in nodes if line_of[i] == l]
    for i in mem:
        x = X0 + xnum[i] * DX
        r = next((k for k, lx in enumerate(rows) if x - lx >= NW + 5), None)
        if r is None: rows.append(x); r = len(rows) - 1
        else: rows[r] = x
        pos[i] = (x, -(y + r * ROW))
    lane_y.append((l, y, y + (len(rows) - 1) * ROW, len(mem)))
    y += max(len(rows) * ROW, (len(desc[l]) + 2) * LH - 6) + GAP
W = X0 + (max(xnum.values()) + 4) * DX
cnt = collections.Counter(state(i) for i in nodes)
o = ['digraph T {', '  graph [bgcolor="#ffffff", splines=curved, outputorder=edgesfirst, pad=0.3];',
     '  node [fontname="Helvetica", fontsize=7.5, fontcolor="%s", style=filled, fixedsize=true, width=%.3f, height=%.3f, penwidth=0.9];' % (INK, NW / 72, NH / 72),
     '  edge [fontname="Helvetica"];']
P = lambda x, yy: 'pos="%.1f,%.1f!"' % (x, yy)
txt = lambda name, s, x, yy, size=11, col=SOFT, w=3.0: '  %s [label="%s", shape=plaintext, style="", fontsize=%s, fontcolor="%s", fixedsize=true, width=%.2f, height=0.42, %s];' % (name, s, size, col, w, P(x, yy))
o.append(txt('title', 'Research tracker: %d items, %d links%s' % (len(nodes), len(E_), span), X0 + 300, 104, 17, INK, 9.6))
o.append(txt('sub', 'Each mark is one research item, placed left to right in the order it was raised. One lane per line of work.', X0 + 318, 84, 11, SOFT, 10.2))
for n, (l, y0, y1, k) in enumerate(lane_y, 1):
    ls = (['Line %d' % n] if l != '~' else ['No line yet']) + desc[l] + ['%d items' % k]
    lw = X0 - 18
    o.append('  lane%d [label="%s", shape=plaintext, style="", fontsize=10.5, fontcolor="%s", fixedsize=true, width=%.2f, height=%.2f, %s];'
             % (n, ''.join(x.replace('"', "'") + '\\l' for x in ls), SOFT, lw / 72, len(ls) * LH / 72, P(8 + lw / 2, -(y0 - NH / 2 - 2 + len(ls) * LH / 2))))
    o.append('  sep%d [label="", shape=box, style=filled, fillcolor="#e7e7e7", color="#e7e7e7", fixedsize=true, width=%.2f, height=0.008, %s];' % (n, W / 72, P(W / 2, -(y0 - GAP / 2 - 2))))
rs = [i for i in nodes if i[0] == 'R' and i in date]
ticks = [(d, day(d, '%b')) for d in sorted({date[rs[k * len(rs) // 5]] for k in range(5) if rs})]   # up to five dates
def first_at(d):                                               # first item from which most following items are dated >= d
    for k, i in enumerate(rs):
        w = sorted(date[j] for j in rs[k:k + 7])
        if w[len(w) // 2] >= d and date[i] >= d: return xnum[i]
last = None
for k, (d, lab) in enumerate(ticks):
    xn = first_at(d)
    if xn is None or (last is not None and xn - last < 6): continue   # labels would overlap
    last = xn
    x = X0 + xn * DX - NW / 2 - 3
    o.append(txt('tick%d' % k, lab, x, 16, 10, SOFT, 0.8))
    o.append('  tk%d [label="", shape=box, style=filled, fillcolor="#e7e7e7", color="#e7e7e7", fixedsize=true, width=0.008, height=%.2f, %s];' % (k, (y - GAP + 8) / 72, P(x, -(y - GAP) / 2 + 4)))
for i in nodes:
    sh, fill, stroke, _ = STYLE[state(i)]
    o.append('  %s [shape=%s, fillcolor="%s", color="%s", %s];' % (i, sh, fill, stroke, P(*pos[i])))
o += ['  %s -> %s [%s];' % (a, b, ES[k]) for a, b, k in E_]
ly = -(y + 6)                                             # legend row under the lanes
for k, s in enumerate(('done', 'open', 'paused')):
    sh, fill, stroke, lab = STYLE[s]
    o.append('  L_%s [label="", shape=%s, fillcolor="%s", color="%s", %s];' % (s, sh, fill, stroke, P(X0 + k * 150, ly)))
    o.append(txt('Lt_%s' % s, '%s (%d)\\l' % (lab, cnt[s]), X0 + k * 150 + 72, ly, 10.5, INK, 1.4))
for k, (kind, lab) in enumerate([('from', 'raised from'), ('feeds', 'feeds'), ('blocked', 'blocks'), ('supersedes', 'supersedes')]):
    x = X0 + 520 + k * 190
    o.append('  La_%s [shape=point, width=0.01, style=invis, %s]; Lb_%s [shape=point, width=0.01, style=invis, %s]; La_%s -> Lb_%s [%s];' % (kind, P(x, ly), kind, P(x + 46, ly), kind, kind, ES[kind]))
    o.append(txt('Le_%s' % kind, lab + '\\l', x + 112, ly, 10.5, INK, 1.6))
o.append('}')
if __name__ == '__main__':                                # tracker_map_html.py imports everything above
    dot = os.path.join(HERE, 'tracker-picture.dot'); open(dot, 'w').write('\n'.join(o) + '\n')
    for fmt, extra in (('svg', []), ('png', ['-Gdpi=120'])):
        subprocess.run(['neato', '-n', '-T' + fmt] + extra + [dot, '-o', dot[:-3] + fmt], check=True)
    print('items %d, links %d, states %s, lanes %s' % (len(nodes), len(E_), dict(cnt), [(n + 1, k) for n, (_, _, _, k) in enumerate(lane_y)]))
    print(dict(collections.Counter(k for _, _, k in E_)))
