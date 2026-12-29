#!/usr/bin/env python3
"""Mechanical index of tracker.md: no paraphrase, no judgement.

Usage: python3 plan_index.py [data folder] [--checklist-only] [--init-baseline]
The data folder (default: the current directory) holds tracker.md (the items) and links.yaml (the links
between them); everything is read from it and written to it.

For every item (S<n>, R<n>, including entries like "R12(f)" and "R12 addendum 3") it records
verbatim: section, line ranges of its own entries, the text after its last "Status:", every
run-log entry that names it (date, line, status words found next to the name), the other
items it names, and the files it names (with an existence check). Conflicts are flagged,
never resolved: the item's own status says one thing and a later log entry another.

Output: plan-index.json (data) and plan-index-report.md (flags), next to the tracker.

Checklist (open points only; first section of the report, and "checklist: " lines on stdout):
(A) every open R/S item (open as in `current`) has an entry under `items:` in links.yaml;
(B) every R/S item whose current status text has a stuck word (PAUSED, STOPPED, BLOCKED; "blocked
    on", "stalled" in any case) has a dated "[Missing YYYY-MM-DD: ...]" in one of its own entries;
(C) the open list was read after the newest run-log entry. A read is recorded as its own run-log entry
      - YYYY-MM-DD LIST-READ after <what prompted it>: no match.
      - YYYY-MM-DD LIST-READ after <what prompted it>: matches R12, R34 (<free text>).
    and creates no log mention for the items it names. Run-log entries (and "### " headings) count when
    they stand after the last valid LIST-READ in the file, or carry an explicit date later than its date.
(D) dependencies from links.yaml: a flag is raised when the SOURCE of a dependency changed after the
    DEPENDENT last changed or was last checked. Two dates per item:
      changed(i) = the newest date among the "[Status update YYYY-MM-DD" notes in i's own entries and the
        dated run-log entries naming i (every status update counts, not only the last one); for an item
        with none of these, the newest date in parentheses at the head of its own entries
        ("- R12 (2026-11-18, ...): ..." or "- R12 (2026-11-18): ..."); else none, older than every date;
      seen(i) = the later of changed(i) and the newest "[Checked YYYY-MM-DD: ...]" note in i's own entries.
      D1 item X has `blocked_by: [Y]`, or item Y has `feeds: [X]`, and changed(Y) > seen(X): recheck X;
      D2 item X lists concept C under `concepts:`, X is not in C's `rests_on`, and C.updated > seen(X): recheck X;
      D3 concept C has Y in `rests_on` and changed(Y) > C.updated: update the concept;
      D4 X has `blocked_by: [Y]`, X is open, Y is not (open as in `current`), and changed(Y) > seen(X):
         unblocked? On such an edge D4 is printed instead of D1.
    D1 and D2 apply whether X is open or finished: a finished result whose input changed is the point.
    A "[Checked YYYY-MM-DD: ...]" note records that the item was checked against its inputs: it clears the
    D1, D2, D4 flags on the item whose source changed on or before its date, and it is NOT a change of the
    item, so it raises nothing on the item's dependents or on concepts resting on it (a status update does:
    it is a change). The index cuts such notes out of the entry before reading it, so a note appended to an
    existing line leaves plan-index.json byte-identical and counts for nothing else (not a status update for
    (A)/(B), not a status word, no item or file names); a note on a line of its own shifts the line numbers
    recorded below it, as any added line does. Its text must not contain "]".
    Dependents are R/S items only (the W items of a write-up file carry no dated updates, so a flag on
    one could never be cleared); links to ids that have no entry in the tracker are skipped.
    Comparison: a flag needs the source's date STRICTLY later than the dependent's, so a status update, a
    run-log entry or a Checked note on X dated on or after the source's change date clears D1, D2 and D4,
    and setting C.updated to the date of Y's change or later clears D3. Limit: dates have day resolution,
    so when source and dependent change on the same day no flag is raised, even if the source changed
    later that day than the dependent was checked. If links.yaml cannot be read, (A) and (D) are skipped
    with one line; if its contents are malformed, (D) alone is skipped with one line.
Baseline: checklist-baseline.json beside the tracker ({"date", "exempt_links", "exempt_missing"}),
written once by --init-baseline (it refuses to overwrite). An exempt item counts as backlog until it
gets a status update or a log mention dated after the baseline date; (C) counts only run-log entries
dated on or after that date; (D) likewise counts a flag as an open point when its source's change date
(changed(Y) for D1, D3, D4; C.updated for D2) is on or after the baseline date, and as backlog (one
count) when it is before.
Flags: --checklist-only prints only the checklist lines (files are written as usual); --init-baseline.
Environment (optional): PLAN_INDEX_TRACKER (tracker path; outputs go beside it), PLAN_INDEX_KNOWLEDGE (links
path), PLAN_INDEX_WRITEUP (a file of write-up items W<n>, relative to the data folder; unset: no W items).
"""
import datetime, json, os, pathlib, re, sys

DATA = os.path.abspath(next((a for a in sys.argv[1:] if not a.startswith('-')), '.'))      # the data folder
PLAN = os.environ.get('PLAN_INDEX_TRACKER') or os.path.join(DATA, 'tracker.md')
KNOW = os.environ.get('PLAN_INDEX_KNOWLEDGE') or os.path.join(DATA, 'links.yaml')
OUT = os.path.dirname(os.path.abspath(PLAN))      # outputs beside the tracker
BASELINE = os.path.join(OUT, 'checklist-baseline.json')
CHECKLIST_ONLY = '--checklist-only' in sys.argv
INIT_BASELINE = '--init-baseline' in sys.argv
if INIT_BASELINE and os.path.exists(BASELINE):
    sys.exit('plan_index.py: %s exists; not overwritten (rename it first to make a new baseline)' % BASELINE)

lines = open(PLAN, encoding='utf-8').read().split('\n')

# entries: a line starting with "- " opens an entry; indented lines continue it
entries, cur, section = [], None, None
for i, ln in enumerate(lines, 1):
    if ln.startswith('## '):
        section = ln[3:].strip()
        cur = None
        continue
    if ln.startswith('- '):
        cur = {'start': i, 'end': i, 'section': section, 'text': ln[2:]}
        entries.append(cur)
    elif cur is not None and ln.startswith('  ') and ln.strip():
        cur['end'] = i
        cur['text'] += ' ' + ln.strip()
    elif not ln.strip():
        cur = None

ID_HEAD = re.compile(r'^((?:S|R)\d+[a-z]?)\b')
ID_ANY = re.compile(r'(?<![A-Za-z0-9])((?:S|R)\d{1,3}[a-z]?)(?![0-9])')
DATE = re.compile(r'^(\d{4}-\d{2}-\d{2})')
STATUS_WORDS = re.compile(r'\b(DONE|SETTLED|OPEN|RUNNING|PAUSED|STOPPED|CLOSED|NEGATIVE|REFUTED|'
                          r'not started|awaiting|queued)\b')
FILE = re.compile(r'(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:md|py|lean|tex|npz|txt|pdf|mat|pkl))\b')

LOWER_WORDS = re.compile(r'\b(not started|awaiting|queued)\b', re.I)

def is_open(text):         # OPEN/RUNNING/PAUSED in capitals, or 'not started'/'awaiting'/'queued' in any case
    return bool(re.search(r'\b(OPEN|RUNNING|PAUSED)\b|^open\b', text) or LOWER_WORDS.search(text))

def has_status_word(text):
    return bool(STATUS_WORDS.search(text) or LOWER_WORDS.search(text))

def current(r):            # (status text shown, open?); an update without any status word does not close an item
    upd = (r.get('status_update') or {}).get('text')
    own = r.get('own_status') or ''
    if upd and has_status_word(upd):
        return upd, is_open(upd)
    if upd:
        return ('%s [update has no status word; open/closed from the own status: %s]' % (upd[:80], own[:60]),
                is_open(own))
    return own, is_open(own)

def base(i):               # R12(f) -> R12, R12c -> R12
    m = re.match(r'([SR]\d+)', i)
    return m.group(1) if m else i

# checklist bookkeeping, kept out of `items` so that plan-index.json does not change
LR_HEAD = re.compile(r'\s*(?:\d{4}-\d{2}-\d{2}\W{0,3})?LIST-READ\b')     # an attempted LIST-READ entry
chk_upd_dates, chk_dated_missing, chk_undated_missing, list_reads = {}, set(), set(), []
CHECKED = re.compile(r'\s*\[Checked (\d{4}-\d{2}-\d{2})[^\]]*\]')        # check (D): a dependent's check note
HEAD_DATE = re.compile(r'^(?:S|R)\d+[a-z]?\S*?\s*\((\d{4}-\d{2}-\d{2})(?=[,)])')   # "R12 (2026-11-18, ..."
chk_checked, chk_head_dates = {}, {}

items = {}
def item(i):
    return items.setdefault(i, {'id': i, 'entries': [], 'own_status': None, 'own_status_line': None,
                                'log_mentions': [], 'names_items': set(), 'files': set()})

for e in entries:
    m = ID_HEAD.match(e['text'])
    d = DATE.match(e['text'])
    if m and not d:                                      # an item's own entry
        it = item(base(m.group(1)))
        chk_checked.setdefault(it['id'], set()).update(CHECKED.findall(e['text']))
        e['text'] = CHECKED.sub('', e['text'])           # the index never sees a Checked note
        hd = HEAD_DATE.match(e['text'])
        if hd:
            chk_head_dates.setdefault(it['id'], set()).add(hd.group(1))
        head = e['text'][:160]
        it['entries'].append({'lines': [e['start'], e['end']], 'section': e['section'], 'head': head})
        st = [mm.start() for mm in re.finditer(r'Status:', e['text'])]
        if st:
            it['own_status'] = e['text'][st[-1] + 7:st[-1] + 7 + 220].strip()
            it['own_status_line'] = e['start']
        if len(it['entries']) == 1:
            it['question'] = e['text'][:260]
        mi = list(re.finditer(r'\[Missing(?: (\d{4}-\d{2}-\d{2}))?: ([^\]]*)\]', e['text']))
        if mi:                                           # the last "[Missing ...: ...]" counts
            it['missing'] = {'date': mi[-1].group(1), 'text': mi[-1].group(2).strip()}
        up = list(re.finditer(r'\[Status update (\d{4}-\d{2}-\d{2})[^:]*(?:\([^)]*\))?: (.*?)\.\]', e['text']))
        if up:                                           # a dated update overrides the original status
            it['status_update'] = {'date': up[-1].group(1), 'text': up[-1].group(2)}
        chk_upd_dates.setdefault(it['id'], set()).update(re.findall(r'\[Status update (\d{4}-\d{2}-\d{2})', e['text']))
        if re.search(r'\[Missing \d{4}-\d{2}-\d{2}: [^\]]*\]', e['text']):
            chk_dated_missing.add(it['id'])
        elif re.search(r'\[Missing: [^\]]*\]', e['text']):
            chk_undated_missing.add(it['id'])
        for n in ID_ANY.findall(e['text']):
            if base(n) != it['id']:
                it['names_items'].add(base(n))
        it['files'].update(FILE.findall(e['text']))
        if len(it['entries']) == 1:                      # origin links: "(from R..)" in the item's opening
            for g in re.findall(r'\(from ([^)]*)\)', e['text'][:300]):
                it.setdefault('from_items', set()).update(base(n) for n in ID_ANY.findall(g))
    else:                                                # run-log or other dated entry
        if LR_HEAD.match(e['text']):                     # a LIST-READ names items without being about them
            list_reads.append(e)
            continue
        date = d.group(1) if d else None
        named = {base(n) for n in ID_ANY.findall(e['text'])}
        first = ID_ANY.search(e['text'][:80])                 # the item a log line is about names it first
        if first:
            item(base(first.group(1)))['files'].update(FILE.findall(e['text']))
        for n in named:
            it = item(n)
            # status words within 120 characters after the first mention of n
            k = re.search(r'(?<![A-Za-z0-9])' + n + r'(?![0-9])', e['text'])
            window = e['text'][k.start():k.start() + 120] if k else ''
            it['log_mentions'].append({'date': date, 'line': e['start'],
                                       'status_words': sorted(set(w for w in STATUS_WORDS.findall(window))),
                                       'excerpt': window})

# write-up items W<n>, from the file named by PLAN_INDEX_WRITEUP if it is set: same verbatim treatment
CHK = os.environ.get('PLAN_INDEX_WRITEUP')
clines = open(os.path.join(DATA, CHK), encoding='utf-8').read().split('\n') if CHK else []
k = 0
while k < len(clines):
    m = re.match(r'^(?:- )?(W\d+)[. ]', clines[k])
    if m:
        a = k
        while k + 1 < len(clines) and clines[k + 1].strip() and not re.match(r'^(?:- )?W\d+[. ]', clines[k + 1]):
            k += 1
        text = ' '.join(x.strip() for x in clines[a:k + 1])
        it = item(m.group(1))
        it['entries'].append({'lines': [a + 1, k + 1], 'section': 'checklist', 'head': text[:160],
                              'file': CHK})
        st = [mm.start() for mm in re.finditer(r'Status:', text)]
        if st:
            it['own_status'] = text[st[-1] + 7:st[-1] + 7 + 220].strip()
            it['own_status_line'] = a + 1
        for n in ID_ANY.findall(text):
            it['names_items'].add(base(n))
        it['files'].update(FILE.findall(text))
    k += 1

def exists(f):             # relative to the data folder or to a folder above it (the project root is one)
    for base_dir in (DATA, *pathlib.Path(DATA).parents):
        if os.path.exists(os.path.join(base_dir, f)):
            return True
    return False

flags = []
out = []
order = lambda i: (i[0], int(re.match(r'[SRW](\d+)', i).group(1)))
for i in sorted(items, key=order):
    it = items[i]
    own = (it['own_status'] or '')
    own_words = set(STATUS_WORDS.findall(own))
    later_done = [m for m in it['log_mentions'] if {'DONE', 'SETTLED', 'CLOSED'} & set(m['status_words'])]
    if not it['entries']:
        flags.append((i, 'named in the log but has no item entry of its own'))
    unchecked = [m['line'] for m in it['log_mentions'] if re.search(r'unchecked|not independently checked', m['excerpt'])]
    lean = [m['line'] for m in it['log_mentions'] if re.search(r'Lean', lines[m['line'] - 1][:120])]
    it['unchecked_lines'], it['lean_lines'] = unchecked, lean
    if it.get('status_update'):
        own_words = set(STATUS_WORDS.findall(it['status_update']['text']))
        later_done = [m for m in later_done if m['date'] and m['date'] > it['status_update']['date']]
    if own_words & {'OPEN', 'not started', 'RUNNING', 'awaiting', 'queued'} and later_done:
        flags.append((i, 'own status says %s, but log line(s) %s say DONE/SETTLED near the name'
                      % (sorted(own_words), [m['line'] for m in later_done])))
    if it.get('status_update') and not has_status_word(it['status_update']['text']):
        flags.append((i, 'last [Status update] has no status word (OPEN/DONE/...); openness taken from the own status'))
    if it['entries'] and it['own_status'] is None and not it.get('status_update') \
            and it['entries'][0]['section'] != 'Settled':
        flags.append((i, 'item entry has no "Status:"'))
    missing = sorted(f for f in it['files'] if '/' in f or f.startswith('r') and not exists(f))
    missing = [f for f in missing if not exists(f)]
    if missing:
        flags.append((i, 'files named but not found: %s' % missing))
    rec = dict(it)
    rec['names_items'] = sorted(it['names_items'], key=order)
    rec['files'] = sorted(it['files'])
    rec['from_items'] = sorted(it.get('from_items', set()) - {i}, key=order)
    out.append(rec)

# ---- checklist: open points only ----
STUCK = re.compile(r'\b(?:PAUSED|STOPPED|BLOCKED)\b|(?i:\bblocked on\b|\bstalled\b)')
LR_FORM = re.compile(r'(\d{4}-\d{2}-\d{2}) LIST-READ after (.+?): (no match\b|matches\b)(.*)$')
LR_HINT = ('the form is "YYYY-MM-DD LIST-READ after <what prompted it>: no match." or '
           '"... : matches R<n>, R<m> (<free text>)."')

def lr_parse(e):           # (date, None) for a valid LIST-READ, (None, reason) otherwise
    m = LR_FORM.match(e['text'])
    if not m:
        return None, LR_HINT
    if not m.group(2).strip():
        return None, 'empty "after" text; ' + LR_HINT
    if m.group(3) == 'matches' and not ID_ANY.findall(m.group(4).split('(')[0]):
        return None, '"matches" without an item id; ' + LR_HINT
    return m.group(1), None

def run_log_units():       # run-log entries and "### " headings in file order, each with a date
    start = next((i for i, x in enumerate(lines, 1) if x.startswith('## Run log')), None)
    if start is None:
        return []
    end = next((i for i, x in enumerate(lines, 1) if i > start and x.startswith('## ')), len(lines) + 1)
    lr_starts = {e['start'] for e in list_reads}
    units = [{'line': e['start'], 'text': e['text'], 'lr': e['start'] in lr_starts}
             for e in entries if start < e['start'] < end]
    units += [{'line': i, 'text': x[4:], 'lr': False}
              for i, x in enumerate(lines, 1) if start < i < end and x.startswith('### ')]
    units.sort(key=lambda u: u['line'])
    prev = None
    for u in units:        # explicit date: leading, else the first one in the first 100 characters
        m = DATE.match(u['text']) or re.search(r'\d{4}-\d{2}-\d{2}', u['text'][:100])
        u['explicit'] = m.group(0) if m else None
        u['date'] = prev = u['explicit'] or prev            # undated: the date of the unit before it
    return units

def changed_on(i):         # changed(i) of (D): newest [Status update DATE] in i's own entries or dated run-log entry naming i;
    ds = set(chk_upd_dates.get(i, ()))                   # without either, the newest head date "R.. (DATE, ..."
    ds.update(m['date'] for m in (items.get(i) or {}).get('log_mentions', ()) if m['date'])
    ds = ds or set(chk_head_dates.get(i, ()))
    return max(ds) if ds else None

def seen_on(i):            # seen(i) of (D): the later of changed(i) and i's newest [Checked DATE ...] note
    ds = set(chk_checked.get(i, ())) | ({changed_on(i)} - {None})
    return max(ds) if ds else None

def link_ids(v):           # a links.yaml link value (list, one id, or empty) -> list of id strings
    return [] if v is None else [str(x) for x in (v if isinstance(v, list) else [v])]

def dependency_flags(kb):  # check (D) -> sorted [(source's change date, kind, text)]
    concepts, kitems = kb.get('concepts') or {}, kb.get('items') or {}
    real = lambda i: i in items and bool(items[i]['entries'])     # an id with an entry in the tracker
    dep = lambda i: i[:1] in ('R', 'S') and real(i)                 # dependents: R/S items only
    def cupd(c):           # a concept's `updated` as YYYY-MM-DD, or None
        u = str((concepts.get(c) or {}).get('updated')) if isinstance(concepts.get(c), dict) else ''
        return u if re.match(r'^\d{4}-\d{2}-\d{2}$', u) else None
    rests = {str(c): set(link_ids(cd.get('rests_on'))) for c, cd in concepts.items() if isinstance(cd, dict)}
    ch = {i: changed_on(i) for i in items}
    sn = {i: seen_on(i) for i in items}
    edges = {}             # (dependent, source) -> link kinds
    for x, a in kitems.items():
        for y in link_ids(a.get('blocked_by')):
            edges.setdefault((str(x), y), set()).add('blocked_by')
        for y in link_ids(a.get('feeds')):
            edges.setdefault((y, str(x)), set()).add('feeds')
    res = []
    for (x, y), via in edges.items():
        if x == y or not dep(x) or not real(y) or not ch[y] or ch[y] <= (sn[x] or ''):
            continue
        if 'blocked_by' in via and current(items[x])[1] and not current(items[y])[1]:
            res.append(('D4', order(x), order(y), ch[y],
                        '%s is blocked by %s, which is no longer open: unblocked?' % (x, y)))
        else:
            res.append(('D1', order(x), order(y), ch[y],
                        "%s depends on %s (%s), which changed %s after %s's last change or check %s: recheck %s"
                        % (x, y, ', '.join(sorted(via)), ch[y], x, sn[x] or 'none (no dated change)', x)))
    for x, a in kitems.items():
        x = str(x)
        if not dep(x):
            continue
        for c in sorted(set(link_ids(a.get('concepts')))):
            u = cupd(c)
            if x in rests.get(c, ()):
                continue   # X is a source of C, not its dependent
            if u and u > (sn[x] or ''):
                res.append(('D2', order(x), c, u, "%s uses concept %s, updated %s after %s's last change or check %s: "
                            "recheck %s" % (x, c, u, x, sn[x] or 'none (no dated change)', x)))
    for c, cd in concepts.items():
        u = cupd(c)
        for y in sorted(set(link_ids(cd.get('rests_on'))) if isinstance(cd, dict) else [], key=str):
            if real(y) and ch[y] and ch[y] > (u or ''):
                res.append(('D3', str(c), order(y), ch[y], "concept %s rests on %s, which changed %s after the "
                            "concept's update %s: update the concept" % (c, y, ch[y], u or 'none')))
    res.sort(key=lambda t: t[:3])
    return [(src, kind, text) for kind, _, _, src, text in res]

def checklist(base_line):  # -> (lines, offenders of A, offenders of B); base_line = parsed baseline or None
    try:                   # links.yaml feeds (A) and (D); if it cannot be read both are skipped, B and C run
        import yaml
        kb = yaml.safe_load(open(KNOW, encoding='utf-8')) or {}
        if not isinstance(kb, dict):
            raise ValueError('its top level is not a mapping')
        placed, kb_err = {str(k) for k in (kb.get('items') or {})}, None
    except Exception as ex:
        if INIT_BASELINE:  # a baseline without (A)'s offenders would be wrong
            raise
        kb, placed, kb_err = None, None, ' '.join(('%s: %s' % (type(ex).__name__, ex)).split())[:200]
    bdate = base_line['date'] if base_line else None
    ex_links = set(base_line.get('exempt_links', [])) if base_line else set()
    ex_missing = set(base_line.get('exempt_missing', [])) if base_line else set()
    def changed(i):        # a status update or a log mention dated after the baseline date ends the exemption
        return any(d > bdate for d in chk_upd_dates.get(i, ())) or \
            any(m['date'] and m['date'] > bdate for m in items[i]['log_mentions'])
    la, lb, offa, offb, back_a, back_b = [], [], [], [], 0, 0
    for r in out:
        i = r['id']
        if i[0] not in 'RS':
            continue
        cur, op = current(r)
        if op and placed is not None and i not in placed:
            offa.append(i)
            if i in ex_links and not changed(i):
                back_a += 1
            else:
                la.append('%s: no line or links in links.yaml' % i)
        m = STUCK.search(cur)
        if m and i not in chk_dated_missing:
            offb.append(i)
            if i in ex_missing and not changed(i):
                back_b += 1
            else:
                w = m.group(0) if m.group(0).isupper() else '"%s"' % m.group(0)
                lb.append('%s: status %s but no [Missing ...] note%s' % (
                    i, w, ' (only an undated [Missing: ...])' if i in chk_undated_missing else ''))
    lc = []
    units = run_log_units()
    in_log = {u['line'] for u in units if u['lr']}
    for e in list_reads:
        dt, why = lr_parse(e)
        if e['start'] not in in_log:
            lc.append('l. %d: LIST-READ entry outside the "## Run log" section' % e['start'])
        elif why:
            lc.append('l. %d: malformed LIST-READ entry: %s' % (e['start'], why))
    valid = [(u, lr_parse(u)[0]) for u in units if u['lr'] and lr_parse(u)[0]]
    last, ldate = valid[-1] if valid else (None, None)
    new = [u for u in units if not u['lr'] and (bdate is None or (u['date'] or '') >= bdate)
           and (last is None or u['line'] > last['line'] or (u['explicit'] or '') > ldate)]
    if new:
        first = 'first: l. %d, %s' % (new[0]['line'], new[0]['date'] or 'undated')
        if last:
            lc.append('%d run-log entries since the last list read (%s)' % (len(new), first))
        elif bdate:
            lc.append('%d run-log entries dated on or after the baseline %s and no list read yet (%s)'
                      % (len(new), bdate, first))
        else:
            lc.append('%d run-log entries and no list read recorded; no checklist-baseline.json (%s)'
                      % (len(new), first))
    ld, back_d = [], 0
    if kb_err:
        ld = ['checks A and D skipped: cannot read links.yaml (%s)' % kb_err]
    else:
        try:
            for src, kind, text in dependency_flags(kb):
                if bdate and src < bdate:              # the source changed before the baseline date: backlog
                    back_d += 1
                else:
                    ld.append(text)
        except Exception as ex:
            ld, back_d = ['check D skipped: links.yaml malformed (%s)'
                          % ' '.join(('%s: %s' % (type(ex).__name__, ex)).split())[:200]], 0
    res = la + lb + lc + ld
    backlog = []
    if back_a:
        backlog.append('%d items without links' % back_a)
    if back_b:
        backlog.append('%d stuck items without a missing note' % back_b)
    if back_d:
        backlog.append('%d dependency flags' % back_d)
    if backlog:
        bl = 'backlog (exempt until they change): ' + ', '.join(backlog)
        res = res + [bl] if res else ['clean; ' + bl]
    return (res or ['clean']), offa, offb

try:
    if INIT_BASELINE:
        _, offa, offb = checklist(None)
        bl = {'date': datetime.date.today().isoformat(), 'exempt_links': sorted(offa, key=order),
              'exempt_missing': sorted(offb, key=order)}
        with open(BASELINE, 'w') as f:
            json.dump(bl, f, indent=1)
            f.write('\n')
    base_line = json.load(open(BASELINE)) if os.path.exists(BASELINE) else None
    check_lines = checklist(base_line)[0]
except Exception as ex:
    if INIT_BASELINE:
        raise
    check_lines = ['checklist failed: %s: %s' % (type(ex).__name__, ex)]

json.dump(out, open(os.path.join(OUT, 'plan-index.json'), 'w'), indent=1, ensure_ascii=False)
with open(os.path.join(OUT, 'plan-index-report.md'), 'w') as f:
    f.write('# Mechanical index of tracker.md: flags\n\n')
    f.write('## Checklist (open points only; resolve each or say why not)\n\n')
    for x in check_lines:
        f.write('- %s\n' % x)
    f.write('\n')
    # running plans: every plan file's "## Plan state" block, verbatim, with unchecked clauses flagged
    import glob
    f.write('## Running plans (generated from each plan file\'s "## Plan state" block; read at every agent '
            'completion, before the open list)\n\n')
    nplans = 0
    for pf in sorted(glob.glob(os.path.join(DATA, '*.md'))):
        pl = open(pf, encoding='utf-8').read().split('\n')
        k = next((j for j, x in enumerate(pl) if x.startswith('## Plan state')), None)
        if k is None:
            continue
        nplans += 1
        blk = []
        for x in pl[k + 1:]:
            if x.startswith('## '):
                break
            blk.append(x)
        while blk and not blk[-1].strip():
            blk.pop()
        f.write('### %s (l. %d)\n\n' % (os.path.basename(pf), k + 1))
        for x in blk:
            f.write(x + '\n')
        warn = []
        if not any(re.search(r'Updated \d{4}-\d{2}-\d{2}', x) for x in blk):
            warn.append('no "Updated YYYY-MM-DD" line')
        if any(re.search(r'\bUNCHECKED\b', x) for x in blk):
            warn.append('a stop-rule clause is UNCHECKED')
        if not any(re.match(r'\s*- Next', x) for x in blk):
            warn.append('no "- Next ..." line')
        if warn:
            f.write('\nFLAG: %s\n' % '; '.join(warn))
        f.write('\n')
    if not nplans:
        f.write('(no plan file has a "## Plan state" block)\n\n')
    f.write('Generated by scripts/plan_index.py; verbatim extraction, no judgement. %d items, %d entries parsed, '
            '%d flags.\n\n' % (len(out), len(entries), len(flags)))
    for i, msg in flags:
        f.write('- %s: %s\n' % (i, msg))
    f.write('\n## Items whose current status contains OPEN / RUNNING / PAUSED (verbatim)\n\n')
    for r in out:
        cur, op = current(r)
        if op:
            f.write('- %s (l. %s): %s\n' % (r['id'], r['entries'][0]['lines'][0] if r['entries'] else '-', cur[:200]))
    f.write('\n## Open items and what each is missing (read this section WHOLE at every new result; do not grep)\n\n')
    f.write('Convention: an item blocked on an ingredient carries "[Missing YYYY-MM-DD: <the ingredient, by its '
            'properties>]" in its own entry; the last one counts. Items without it show their question and status '
            'only.\n\n')
    for r in out:
        cur, op = current(r)
        if op and r['id'][0] != 'W':
            q = re.sub(r'\s+', ' ', r.get('question', ''))
            mis = r.get('missing')
            f.write('- %s: %s ... | status: %s | missing: %s\n' % (
                r['id'], q[:220], cur[:120],
                ('%s (%s)' % (mis['text'], mis['date'] or 'undated')) if mis else '-'))
    f.write('\n## Results resting on agent reports marked unchecked (log lines), with Lean mentions\n\n')
    for r in out:
        if r.get('unchecked_lines'):
            f.write('- %s: unchecked at l. %s%s\n' % (r['id'], r['unchecked_lines'],
                    '; Lean mentions at l. %s' % r['lean_lines'] if r.get('lean_lines') else ''))
if not CHECKLIST_ONLY:
    print(len(out), 'items;', len(entries), 'entries;', len(flags), 'flags')
for x in check_lines:
    print('checklist: ' + x)
