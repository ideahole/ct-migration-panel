"""Regenerates every number in the measurement-traps table (Table 8) and the
deletion diagnostic reported next to it.

Inputs:
  data/trap_tags.csv, data/trap_tag_inventory.csv, data/trap_reverts.csv,
  data/trap_deletion.csv                       (step 12, 2023 dumps)
  data/scan_counters.csv                       (step 1, census)
  data/snapshots/hosts_<wiki>.csv.gz           (step 9)
  results/rq2_age180.json, results/rq2_age180_with_redirects.json
                                               (analysis_rq2_authority.py)
  results/rq3_suffix.json, results/rq3_suffix_dropdb.json,
  results/rq3_suffix_y2016.json                (analysis_rq3_benchmark.py)
"""
import collections, csv, gzip, json, os, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

EDS = ('ca', 'he', 'tr', 'id')
out, res = [], {}


def p(s=''):
    print(s, flush=True)
    out.append(s)


def rd(name):
    return list(csv.DictReader(open(os.path.join(lib.DATA, name), encoding='utf-8')))


def rj(name):
    return json.load(open(os.path.join(lib.RESULTS, name), encoding='utf-8'))


# ---------------------------------------------------------------- trap 1
# Community-defined change tags: raw share of revisions, and the common support
# of the tag inventories across editions.
tags = rd('trap_tags.csv')
inv = collections.defaultdict(dict)
for r in rd('trap_tag_inventory.csv'):
    inv[r['wiki']][r['tag']] = int(r['revisions'])
share = {w: sum(int(r['community_tagged']) for r in tags if r['wiki'] == w) /
            sum(int(r['revisions']) for r in tags if r['wiki'] == w) for w in EDS}
alltags = set().union(*(set(inv[w]) for w in EDS))
shared = sorted(t for t in alltags if sum(t in inv[w] for w in EDS) >= 2)
top2 = {w: sum(n for _, n in sorted(inv[w].items(), key=lambda x: -x[1])[:2]) / sum(inv[w].values()) for w in EDS}
res['trap1'] = {'share': share, 'spread': max(share.values()) / min(share.values()), 'n_tags': len(alltags),
                'shared': {t: {w: inv[w].get(t, 0) for w in EDS} for t in shared}, 'top2_share': top2,
                'n_tags_by_wiki': {w: len(inv[w]) for w in EDS}}
p('Trap 1  revisions with a community-defined tag: ' + ', '.join('%s %.2f%%' % (w, 100 * share[w]) for w in EDS)
  + '  (spread %.0fx)' % res['trap1']['spread'])
p('        %d distinct community tags (%s); in two or more editions: %s'
  % (len(alltags), ', '.join('%s %d' % (w, len(inv[w])) for w in EDS),
     '; '.join('%s %s' % (t, res['trap1']['shared'][t]) for t in shared)))
res['trap1']['top2_tags'] = {w: [t for t, _ in sorted(inv[w].items(), key=lambda x: -x[1])[:2]] for w in EDS}
p('        two most used tags: ' + '; '.join('%s %s' % (w, ', '.join(v)) for w, v in res['trap1']['top2_tags'].items()))
p('        share of tag uses from each edition\'s two most used tags: '
  + ', '.join('%s %.0f%%' % (w, 100 * v) for w, v in top2.items()))

# ---------------------------------------------------------------- trap 2
# Free-text revert summaries, raw and standardized to the pooled tool mix.
rv = {(r['wiki'], r['mode']): (int(r['reverts']), int(r['free_text_summary'])) for r in rd('trap_reverts.csv')}
N = {w: rv[(w, 'tool')][0] + rv[(w, 'manual')][0] for w in EDS}
raw = {w: (rv[(w, 'tool')][1] + rv[(w, 'manual')][1]) / N[w] for w in EDS}
toolsh = {w: rv[(w, 'tool')][0] / N[w] for w in EDS}
manual = {w: rv[(w, 'manual')][1] / rv[(w, 'manual')][0] for w in EDS}
q = sum(rv[(w, 'tool')][0] for w in EDS) / sum(N.values())
std = {w: (1 - q) * manual[w] + q * (rv[(w, 'tool')][1] / rv[(w, 'tool')][0]) for w in EDS}
res['trap2'] = {'raw': raw, 'tool_share': toolsh, 'manual_free': manual, 'pooled_tool_share': q, 'standardized': std}
p('Trap 2  reverts with a free-text summary, raw: ' + ', '.join('%s %.1f%%' % (w, 100 * raw[w]) for w in EDS))
p('        tool-made share: ' + ', '.join('%s %.1f%%' % (w, 100 * toolsh[w]) for w in EDS)
  + '; within manual reverts: ' + ', '.join('%s %.1f%%' % (w, 100 * manual[w]) for w in EDS))
p('        standardized to the pooled tool share %.1f%%: ' % (100 * q)
  + ', '.join('%s %.1f%%' % (w, 100 * std[w]) for w in EDS))

# ---------------------------------------------------------------- trap 3
# Redirects counted as articles: census share and the within-editor contrast.
sc = [r for r in rd('scan_counters.csv') if r['src_lang'] == '_ALL_']
pages = sum(int(r['n_new_ns0']) for r in sc); cont = sum(int(r['n_content']) for r in sc)
cx_all = sum(int(r['n_cx']) for r in sc); cx_cont = sum(int(r['n_cx_content']) for r in sc)
q2 = rj('rq2_age180.json'); q2r = rj('rq2_age180_with_redirects.json')
row = lambda js, k, s: [x for x in js['rows'] if x['key'] == k and x['spec'] == s][0]
res['trap3'] = {'census_share_all_pages': cx_all / pages, 'census_share_content': cx_cont / cont,
                'redirect_share': 1 - cont / pages,
                'with_redirects': {s: row(q2r, 'local', s) for s in ('ed x topic', 'ed x length')},
                'without': {s: row(q2, 'local', s) for s in ('ed x topic', 'ed x length')},
                'native_n': {'with': q2r['n'], 'without': q2['n']}}
p('Trap 3  CT share of creations: all pages %.1f%% vs content pages %.1f%% (redirects %.1f%% of page creations)'
  % (100 * cx_all / pages, 100 * cx_cont / cont, 100 * (1 - cont / pages)))
for s in ('ed x topic', 'ed x length'):
    a, b = res['trap3']['with_redirects'][s], res['trap3']['without'][s]
    p('        local/article, %s: with redirects %+.2f [%+.2f, %+.2f] (wild p %.3f, %d articles in cells) -> '
      'without %+.2f [%+.2f, %+.2f] (wild p %.3f, %d)' % (s, a['b'], a['lo'], a['hi'], a['wild_p'], a['articles'],
                                                         b['b'], b['lo'], b['hi'], b['wild_p'], b['articles']))

# ---------------------------------------------------------------- trap 4
rows = []
for w in ('ca', 'he', 'tr'):
    for r in csv.DictReader(gzip.open(os.path.join(lib.DATA, 'snapshots', 'hosts_%s.csv.gz' % w), 'rt', encoding='utf-8')):
        if r['snapshot'] != 'age180' or r['is_list'] == '1' or not r['creation_bytes'] \
                or int(r['creation_bytes']) <= lib.REDIRECT_BYTES:
            continue
        h = r['hosts'].split() if r['hosts'] else []
        if not h:
            continue
        loc = sum(1 for x in h if lib.is_local(x, lib.LOCAL[w]))
        rows.append({'w': w, 'y': int(r['year']), 'cx': int(r['arm'] == 'cx'), 'topic': r['topic_cell'],
                     'share': loc / len(h)})


def gap(rs, cells):
    """CT-minus-native difference in mean local share: raw, and within cells."""
    cx = [r['share'] for r in rs if r['cx']]
    na = [r['share'] for r in rs if not r['cx']]
    raw_ = sum(cx) / len(cx) - sum(na) / len(na)
    by = collections.defaultdict(list)
    for r in rs:
        by[cells(r)].append(r)
    num = den = 0.0
    for v in by.values():
        c = [r['share'] for r in v if r['cx']]; n = [r['share'] for r in v if not r['cx']]
        if c and n:
            wgt = len(c) * len(n) / (len(c) + len(n))
            num += wgt * (sum(c) / len(c) - sum(n) / len(n)); den += wgt
    return raw_, (num / den if den else float('nan'))


cell = lambda r: (r['w'], r['y'], r['topic'])
ca = [r for r in rows if r['w'] == 'ca']
pre = [r for r in ca if r['y'] <= 2019]; post = [r for r in ca if r['y'] >= 2021]
r_pre, a_pre = gap(pre, cell); r_post, a_post = gap(post, cell)
res['trap4'] = {'raw_pre': r_pre, 'raw_post': r_post, 'within_pre': a_pre, 'within_post': a_post}
p('Trap 4  Catalan CT-minus-native local share before (2015-19) and after (2021-25) the source flip: '
  'raw %+.1f -> %+.1f pp; within year x topic %+.1f -> %+.1f pp' % (100 * r_pre, 100 * r_post, 100 * a_pre, 100 * a_post))
# ---------------------------------------------------------- traps 5 and 6 (RQ2 run)
rowsq = {(r['key'], r['spec']): r for r in q2['rows']}
res['trap5'] = {'editor': rowsq[('nloc', 'editor')], 'length': rowsq[('nloc', 'ed x length')],
                'topic_length': rowsq[('nloc', 'ed x top.+len.')]}
we = [r for r in csv.DictReader(gzip.open(os.path.join(lib.DATA, 'snapshots', 'we2_features.csv.gz'), 'rt', encoding='utf-8'))
      if r['snapshot'] == 'age180' and r['is_redirect'] == '0' and r['is_list'] == '0']
res['trap5']['median_kb'] = {arm: statistics.median(float(r['kb']) for r in we if r['arm'] == arm) for arm in ('cx', 'nat')}
p('Trap 5  median length at 180 days: CT %.2f kB, native %.2f kB' % (res['trap5']['median_kb']['cx'], res['trap5']['median_kb']['nat']))
p('Trap 5  non-local/article within editor %+.2f; editor x length %+.2f; editor x topic + length %+.2f [%+.2f, %+.2f]'
  % (res['trap5']['editor']['b'], res['trap5']['length']['b'], res['trap5']['topic_length']['b'],
     res['trap5']['topic_length']['lo'], res['trap5']['topic_length']['hi']))
res['trap6'] = dict(q2['trap6'])
res['trap6']['multilingual'] = rowsq[('local', 'ed x topic')]
res['trap6']['editor_only'] = rowsq[('local', 'editor')]
m = res['trap6']['multilingual']
p('Trap 6  local/article, Catalan-only classifier %+.2f [%+.2f, %+.2f] (%d cells) vs multilingual %+.2f [%+.2f, %+.2f] '
  '(%d cells); editor only %+.2f; Catalan-only fallback share %s'
  % (q2['trap6']['b'], q2['trap6']['lo'], q2['trap6']['hi'], q2['trap6']['cells'], m['b'], m['lo'], m['hi'], m['cells'],
     rowsq[('local', 'editor')]['b'], ', '.join('%s %.0f%%' % (w, 100 * v) for w, v in sorted(q2['trap6']['fallback'].items()))))

# ---------------------------------------------------------------- trap 7
r0, rdb, r16 = rj('rq3_suffix.json'), rj('rq3_suffix_dropdb.json'), rj('rq3_suffix_y2016.json')
res['trap7'] = {}
for s in ('creation', 'age180'):
    k = 'tr|' + s
    res['trap7'][s] = {'all': [r0[k]['est']['y0'], r0[k]['est']['y1'], r0[k]['est']['dy'], r0[k]['ci']['dy']],
                       'no_database_pages': [rdb[k]['est']['y0'], rdb[k]['est']['y1'], rdb[k]['est']['dy'], rdb[k]['ci']['dy']],
                       'from_2016': [r16[k]['est']['y0'], r16[k]['est']['y1'], r16[k]['est']['dy'], r16[k]['ci']['dy']]}
    f = lambda v: '%.1f -> %.1f (%+.1f [%+.1f, %+.1f])' % (100 * v[0], 100 * v[1], 100 * v[2], 100 * v[3][0], 100 * v[3][1])
    p('Trap 7  Turkish cohort local share, %s: all pages %s; without database-like pages %s; 2016 -> 2025 %s'
      % (s, f(res['trap7'][s]['all']), f(res['trap7'][s]['no_database_pages']), f(res['trap7'][s]['from_2016'])))
db = collections.Counter(); dbhost = collections.Counter()
for r in csv.DictReader(gzip.open(os.path.join(lib.DATA, 'snapshots', 'hosts_tr.csv.gz'), 'rt', encoding='utf-8')):
    if r['snapshot'] != 'creation' or r['year'] != '2015' or r['is_list'] == '1' or not r['creation_bytes'] \
            or int(r['creation_bytes']) <= lib.REDIRECT_BYTES:
        continue
    h = r['hosts'].split() if r['hosts'] else []
    if len(h) >= 10:
        top, n = collections.Counter(h).most_common(1)[0]
        if n >= 0.8 * len(h):
            db[r['arm']] += 1; dbhost[top] += 1
res['trap7']['database_pages_2015'] = dict(db)
res['trap7']['database_hosts_2015'] = dict(dbhost)
p('        2015 Turkish database-like pages at creation: %s; dominant hosts %s' % (dict(db), dict(dbhost)))

# ------------------------------------------------- deletion diagnostic (not a trap)
dl = rd('trap_deletion.csv')
res['deletion'] = {}
for w in EDS:
    agg = collections.defaultdict(lambda: [0, 0])
    for r in dl:
        if r['wiki'] == w:
            agg[((r['experience'], r['creation_size']), r['arm'])][0] += int(r['creations'])
            agg[((r['experience'], r['creation_size']), r['arm'])][1] += int(r['deleted'])
    tot = lambda arm, i: sum(v[i] for (s, a), v in agg.items() if a == arm)
    rr = (tot('cx', 1) / tot('cx', 0)) / (tot('nat', 1) / tot('nat', 0))
    both = [s for s in sorted({s for s, _ in agg}) if agg[(s, 'cx')][0] and agg[(s, 'nat')][0]]
    W = sum(agg[(s, 'cx')][0] + agg[(s, 'nat')][0] for s in both)
    rc = sum((agg[(s, 'cx')][0] + agg[(s, 'nat')][0]) / W * agg[(s, 'cx')][1] / agg[(s, 'cx')][0] for s in both)
    rn = sum((agg[(s, 'cx')][0] + agg[(s, 'nat')][0]) / W * agg[(s, 'nat')][1] / agg[(s, 'nat')][0] for s in both)
    res['deletion'][w] = {'cx_rate': tot('cx', 1) / tot('cx', 0), 'nat_rate': tot('nat', 1) / tot('nat', 0),
                          'raw_ratio': rr, 'std_ratio': rc / rn if rn else float('nan')}
    p('Deletion  %s 2023 creations: CT %.1f%% vs native %.1f%%, ratio %.2f raw -> %.2f standardized by experience x size'
      % (w, 100 * tot('cx', 1) / tot('cx', 0), 100 * tot('nat', 1) / tot('nat', 0), rr, rc / rn))

json.dump(res, open(os.path.join(lib.RESULTS, 'traps.json'), 'w', encoding='utf-8'), indent=1)
lib.write_result('table8_traps.txt', out)
