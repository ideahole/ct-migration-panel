"""Descriptive figures quoted in the text that no table carries.

  * Section 3.2: growth of CT and native creation in Catalan and Hebrew; the
    share of sampled creations whose creation revision could be retrieved, by
    edition, arm and cohort (also quoted in Section 7).
  * Section 4: the redirect share among the sampled native creations of the
    within-editor sample; mean local citations per article at creation and at
    180 days by arm (how many local sources are added after creation); median
    article length by arm (trap 5); editor-topic cells under the Catalan-only
    classifier against the number of editors (trap 6).
  * Section 5: the annual cohort local share at both snapshots.
"""
import collections, csv, gzip, json, os, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

out, res = [], {}


def p(s=''):
    print(s, flush=True)
    out.append(s)


# ------------------------------------------------------------ Section 3.2
ann = collections.defaultdict(lambda: [0, 0])
for r in csv.DictReader(open(lib.PANEL, encoding='utf-8')):
    k = (r['wiki'], r['year_month'][:4])
    ann[k][0] += int(r['new_articles']); ann[k][1] += int(r['translated_articles'])
res['growth'] = {}
for w in ('ca', 'he'):
    n0, c0 = ann[(w, '2015')]; n1, c1 = ann[(w, '2025')]
    g = {'native_change': (n1 - c1) / (n0 - c0) - 1, 'ct_ratio': c1 / c0}
    res['growth'][w] = g
    p('%s 2015 -> 2025: native content creation %+.0f%%, CT creation x%.2f (%+.0f%%)'
      % (w, 100 * g['native_change'], g['ct_ratio'], 100 * (g['ct_ratio'] - 1)))

# retrieval of the creation revision, yearly samples
res['retrieval'] = {}
for w in ('ca', 'he', 'tr'):
    revs = list(csv.DictReader(open(os.path.join(lib.DATA, 'snapshots', 'revisions_%s.csv' % w), encoding='utf-8')))
    keep = {}
    for r in revs:
        k = (r['year'], r['title'])
        if k not in keep or r['create_ts'] > keep[k]['create_ts']:
            keep[k] = r
    got = set()
    for r in csv.DictReader(gzip.open(os.path.join(lib.DATA, 'snapshots', 'hosts_%s.csv.gz' % w), 'rt', encoding='utf-8')):
        if r['snapshot'] == 'creation':
            got.add((r['year'], r['title']))
    c = collections.Counter()
    for k, r in keep.items():
        c[(r['arm'], r['year'], 'n')] += 1
        c[(r['arm'], r['year'], 'got')] += k in got
    res['retrieval'][w] = {}
    for arm in ('cx', 'nat'):
        tot = sum(c[(arm, y, 'got')] for y in map(str, range(2015, 2026))) / sum(c[(arm, y, 'n')] for y in map(str, range(2015, 2026)))
        by = {y: c[(arm, y, 'got')] / c[(arm, y, 'n')] for y in map(str, range(2015, 2026)) if c[(arm, y, 'n')]}
        res['retrieval'][w][arm] = {'all': tot, 'by_year': by}
        p('retrieval %s %s: %.1f%%; by cohort %s' % (w, arm, 100 * tot, ' '.join('%s:%.0f' % (y, 100 * v) for y, v in by.items())))

# ------------------------------------------------------------- Section 4
we = list(csv.DictReader(gzip.open(os.path.join(lib.DATA, 'snapshots', 'we2_features.csv.gz'), 'rt', encoding='utf-8')))
nat = [r for r in we if r['snapshot'] == 'creation' and r['arm'] == 'nat' and r['is_list'] == '0']
res['we2_native_redirect_share'] = sum(r['is_redirect'] == '1' for r in nat) / len(nat)
p('within-editor sample: %.1f%% of sampled native creations are redirects' % (100 * res['we2_native_redirect_share']))
ok = {(r['wiki'], r['title'], r['arm']) for r in we if r['snapshot'] == 'age180' and r['is_redirect'] == '0' and r['is_list'] == '0'}
both = {k for k in ok if any(r['snapshot'] == 'creation' for r in we if (r['wiki'], r['title'], r['arm']) == k)}
cap = lambda r: lib.capped(int(r['local']), int(r['total']))[0]
res['local_by_snapshot'] = {}
for arm in ('cx', 'nat'):
    v = {}
    for snap in ('creation', 'age180'):
        xs = [cap(r) for r in we if r['snapshot'] == snap and (r['wiki'], r['title'], r['arm']) in both and r['arm'] == arm]
        v[snap] = sum(xs) / len(xs)
    res['local_by_snapshot'][arm] = v
    p('local citations per article (articles present at both snapshots), %s: creation %.2f, 180 days %.2f'
      % (arm, v['creation'], v['age180']))
a180 = [r for r in we if r['snapshot'] == 'age180' and r['is_redirect'] == '0' and r['is_list'] == '0']
res['median_kb'] = {arm: statistics.median(float(r['kb']) for r in a180 if r['arm'] == arm) for arm in ('cx', 'nat')}
p('median length at 180 days: CT %.2f kB, native %.2f kB' % (res['median_kb']['cx'], res['median_kb']['nat']))
res['catalan_only_cells'] = {}
for w in ('ca', 'he', 'tr', 'id'):
    rs = [r for r in a180 if r['wiki'] == w]
    cells = len({(r['editor'], r['topic_cell_catalan_only']) for r in rs}); eds = len({r['editor'] for r in rs})
    res['catalan_only_cells'][w] = [cells, eds]
    p('Catalan-only classifier, %s: %d editor-topic cells for %d editors' % (w, cells, eds))

# ------------------------------------------------------------- Section 5
# influence of single editors on the CT-arm local share a_t (endpoint years)
import analysis_rq3_benchmark as A3
data, _ = A3.load()
res['a_leave_one_editor_out'] = {}
for (w, snap, y), d in sorted(data.items(), key=lambda kv: str(kv[0])):
    if y not in (2015, 2025) or not d['cx']:
        continue
    L = sum(a for a, _, _ in d['cx']); T = sum(t for _, t, _ in d['cx'])
    byed = collections.defaultdict(lambda: [0.0, 0.0])
    for a, t, e in d['cx']:
        byed[e][0] += a; byed[e][1] += t
    top, (la, ta) = max(byed.items(), key=lambda kv: kv[1][0])
    share_top = la / L if L else 0.0
    a_wo = (L - la) / (T - ta) if T > ta else float('nan')
    res['a_leave_one_editor_out']['%s|%s|%d' % (w, snap, y)] = {'a': L / T if T else float('nan'),
                                                                'top_editor_share_of_local': share_top, 'a_without_top': a_wo,
                                                                'editors': len(byed)}
    p('CT-arm local share %s %s %d: %.1f%%; top editor holds %.0f%% of local citations; without them %.1f%% (%d editors)'
      % (w, snap, y, 100 * L / T if T else float('nan'), 100 * share_top, 100 * a_wo, len(byed)))
rq3 = json.load(open(os.path.join(lib.RESULTS, 'rq3_suffix.json'), encoding='utf-8'))
for k, v in rq3.items():
    if k != 'meta' and v.get('annual'):
        p('annual cohort local share %-12s %s' % (k, ' '.join('%d:%.1f' % (x['year'], 100 * x['y']) for x in v['annual'])))
        p('annual native-arm local share %-9s %s' % (k, ' '.join('%d:%.1f' % (x['year'], 100 * x['b']) for x in v['annual'])))
lib.write_result('descriptives.txt', out)
json.dump(res, open(os.path.join(lib.RESULTS, 'descriptives.json'), 'w', encoding='utf-8'), indent=1)
