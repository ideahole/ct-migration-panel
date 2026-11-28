"""RQ2: what CT articles cite, compared with the same editors' native articles.

Regenerates Table 4 (specification ladder) and Table 5 (per-edition local
citations) from the fixed-age snapshots of the within-editor sample
(data/snapshots/we2_features.csv.gz, step 11). SNAPSHOT selects the snapshot
(age180, the default, or creation).

  * Redirect creations (creation revision <= 100 bytes) and list pages are
    excluded: they are not articles an editor wrote.
  * Counts use the proportional cap of lib.capped; densities use uncapped counts.
  * Estimator: within-cell demeaning; "+len." rows also partial length-decile
    indicators out within editor-by-topic cells (Frisch-Waugh-Lovell).
  * Intervals: pairs cluster bootstrap over editors (1,500 draws). p-values:
    wild cluster restricted bootstrap with Rademacher weights at the editor
    level (999 draws), for the rows without length partialling.
  * Baselines: the native mean in the whole sample and inside the cells that
    identify the contrast (cells containing both modes).
"""
import collections, csv, gzip, json, math, os, random, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

SNAP = os.environ.get('SNAPSHOT', 'age180')
KEEP_REDIRECTS = os.environ.get('KEEP_REDIRECTS', '0') == '1'   # the measurement trap, for comparison
RULE = os.environ.get('RULE', 'suffix')   # 'augmented' also counts hand-labelled local publishers


def local_labels():
    lab = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(lib.DATA, 'domain_labels_top100.csv'), encoding='utf-8')):
        if r['local_authority'] == '1':
            lab[r['wiki']].add(r['domain'])
    return lab
out = []


def p(s=''):
    print(s, flush=True)
    out.append(s)


def load():
    global LAB
    LAB = local_labels() if RULE == 'augmented' else {}
    rows = []
    f = os.path.join(lib.DATA, 'snapshots', 'we2_features.csv.gz')
    # Topic is an attribute of the article, not of a snapshot: it is read from the
    # 180-day revision (categories are often added after creation) and used for
    # both snapshots; the creation revision is the fallback.
    topic, topic_ca = {}, {}
    for r in csv.DictReader(gzip.open(f, 'rt', encoding='utf-8')):
        k = (r['wiki'], r['editor'], r['title'])
        if r['snapshot'] == 'age180' or k not in topic:
            topic[k], topic_ca[k] = r['topic_cell'], r['topic_cell_catalan_only']
    for r in csv.DictReader(gzip.open(f, 'rt', encoding='utf-8')):
        if r['snapshot'] != SNAP or r['is_list'] == '1' or (r['is_redirect'] == '1' and not KEEP_REDIRECTS):
            continue
        loc, tot = int(r['local']), int(r['total'])
        if RULE == 'augmented':
            h = r['hosts'].split() if r['hosts'] else []
            loc = sum(1 for x in h if lib.is_local(x, lib.LOCAL[r['wiki']]) or x in LAB[r['wiki']])
        kb = float(r['kb'])
        lc, tc = lib.capped(loc, tot)
        rows.append({'wiki': r['wiki'], 'ed': r['wiki'] + '|' + r['editor'], 'cx': int(r['arm'] == 'cx'),
                     'kb': kb, 'topic': topic[(r['wiki'], r['editor'], r['title'])],
                     'topic_ca': topic_ca[(r['wiki'], r['editor'], r['title'])],
                     'nloc': tc - lc, 'local': lc, 'any': int(loc > 0),
                     'ndens': (tot - loc) / kb if kb else 0.0})
    return rows


def deciles(rs):
    k = sorted(r['kb'] for r in rs)
    return [k[int(q * len(k))] for q in (.1, .2, .3, .4, .5, .6, .7, .8, .9)]


def cellkey(r, spec, cuts, topic='topic'):
    if spec == 'editor':
        return r['ed']
    if spec in ('ed x topic', 'ed x top.+len.'):
        return r['ed'] + '|' + r[topic]
    if spec == 'ed x length':
        return r['ed'] + '|L%d' % sum(1 for c in cuts if r['kb'] > c)
    raise ValueError(spec)


def design(rs, key, spec, topic='topic'):
    """Within-cell demeaned (Y, X, cluster) for cells containing both modes."""
    cuts = deciles(rs)
    length = spec == 'ed x top.+len.'
    by = collections.defaultdict(list)
    for r in rs:
        by[r.get('_cid', '') + cellkey(r, spec, cuts, topic)].append(r)
    Y, X, G = [], [], []
    for v in by.values():
        if len({r['cx'] for r in v}) < 2:
            continue
        n = len(v)
        yb = sum(r[key] for r in v) / n
        tb = sum(r['cx'] for r in v) / n
        D = None
        if length:
            D = np.zeros((n, 9))
            for i, r in enumerate(v):
                d = sum(1 for c in cuts if r['kb'] > c)
                if d:
                    D[i, d - 1] = 1
            D -= D.mean(0)
        for i, r in enumerate(v):
            Y.append(r[key] - yb)
            X.append([r['cx'] - tb] + (list(D[i]) if length else []))
            G.append(r['ed'] + r.get('_cid', ''))
    return np.array(Y), np.array(X), G


def beta(rs, key, spec, topic='topic'):
    Y, X, _ = design(rs, key, spec, topic)
    if len(Y) == 0:
        return float('nan')
    return float(np.linalg.lstsq(X, Y, rcond=None)[0][0])


def boot(rs, key, spec, topic='topic', reps=1500, seed=5):
    groups = collections.defaultdict(list)
    for r in rs:
        groups[r['ed']].append(r)
    keys = list(groups)
    rnd = random.Random(seed)
    vals = []
    for _ in range(reps):
        samp = []
        for j in range(len(keys)):
            for r in groups[keys[rnd.randrange(len(keys))]]:
                rr = dict(r); rr['_cid'] = '#%d|' % j
                samp.append(rr)
        v = beta(samp, key, spec, topic)
        if v == v:
            vals.append(v)
    vals.sort()
    return vals[int(.025 * len(vals))], vals[int(.975 * len(vals))]


def wild_p(rs, key, spec, topic='topic', reps=999, seed=11):
    """Wild cluster restricted bootstrap p-value for H0: beta = 0 (editor clusters)."""
    Y, X, G = design(rs, key, spec, topic)
    if len(Y) == 0 or X.shape[1] != 1:
        return float('nan')
    x = X[:, 0]
    sxx = float(x @ x)

    def tstat(y):
        b = float(x @ y) / sxx
        e = y - b * x
        sc = collections.defaultdict(float)
        for xi, ei, g in zip(x, e, G):
            sc[g] += xi * ei
        se = math.sqrt(sum(v * v for v in sc.values())) / sxx
        return b / se if se > 0 else 0.0
    t0 = tstat(Y)
    gid = sorted(set(G))
    idx = {g: i for i, g in enumerate(gid)}
    gi = np.array([idx[g] for g in G])
    rnd = np.random.default_rng(seed)
    cnt = 0
    for _ in range(reps):
        w = rnd.choice([-1.0, 1.0], size=len(gid))
        if abs(tstat(Y * w[gi])) >= abs(t0):     # restricted residuals are Y under H0
            cnt += 1
    return (cnt + 1) / (reps + 1)


def support(rs, spec, topic='topic'):
    cuts = deciles(rs)
    by = collections.defaultdict(list)
    for r in rs:
        by[cellkey(r, spec, cuts, topic)].append(r)
    idc = [k for k, v in by.items() if len({r['cx'] for r in v}) > 1]
    ids = [r for k in idc for r in by[k]]
    return len(idc), len(ids), len({r['ed'] for r in ids}), ids


LABEL = {'nloc': 'non-local/article', 'ndens': 'non-local/kB', 'local': 'local/article', 'any': 'P(>=1 local)'}
SPECS = [('nloc', 'editor'), ('nloc', 'ed x length'), ('nloc', 'ed x topic'), ('nloc', 'ed x top.+len.'),
         ('ndens', 'editor'), ('ndens', 'ed x length'), ('ndens', 'ed x topic'),
         ('local', 'editor'), ('local', 'ed x length'), ('local', 'ed x topic'),
         ('any', 'editor'), ('any', 'ed x length'), ('any', 'ed x topic')]

if __name__ == '__main__':
    rows = load()
    nat = [r for r in rows if not r['cx']]
    res = {'snapshot': SNAP, 'n': len(rows), 'editors': len({r['ed'] for r in rows}), 'rows': [], 'perwiki': []}
    p('=' * 100)
    p('TABLE 4  Adjusted CT-minus-native differences, %s snapshot, redirects and lists excluded, rule=%s' % (SNAP, RULE))
    p('=' * 100)
    p('sample: %d articles (%d CT / %d native), %d editors' % (len(rows), sum(r['cx'] for r in rows), len(nat), res['editors']))
    p('%-18s %-16s %7s %7s %8s %18s %8s   %s' % ('Outcome', 'Cells', 'Base', 'BaseID', 'Diff', '95% CI', 'wild p', 'cells/articles/editors'))
    for key, spec in SPECS:
        c, o, ed, ids = support(rows, spec)
        base = sum(r[key] for r in nat) / len(nat)
        idn = [r for r in ids if not r['cx']]
        base_id = sum(r[key] for r in idn) / len(idn) if idn else float('nan')
        b = beta(rows, key, spec)
        lo, hi = boot(rows, key, spec)
        wp = wild_p(rows, key, spec)
        res['rows'].append({'key': key, 'spec': spec, 'base': base, 'base_id': base_id, 'b': b, 'lo': lo, 'hi': hi,
                            'wild_p': wp, 'cells': c, 'articles': o, 'editors': ed})
        p('%-18s %-16s %7.2f %7.2f %+8.2f  [%+6.2f,%+6.2f] %8s   %d/%d/%d'
          % (LABEL[key], spec, base, base_id, b, lo, hi, ('%.3f' % wp) if wp == wp else '--', c, o, ed))
    p('')
    NAMES = {'ca': 'Catalan', 'he': 'Hebrew', 'tr': 'Turkish', 'id': 'Indonesian'}
    for spec in ('ed x length', 'ed x topic'):
        p('TABLE 5  Per-edition difference in local citations per article (%s cells)' % spec)
        for lab, sub in [(NAMES[w], [r for r in rows if r['wiki'] == w]) for w in ('ca', 'he', 'tr', 'id')] + \
                        [('Pooled', rows), ('Pooled w/o id', [r for r in rows if r['wiki'] != 'id'])]:
            c, o, ed, ids = support(sub, spec)
            idn = [r for r in ids if not r['cx']]
            natn = [r for r in sub if not r['cx']]
            b = beta(sub, 'local', spec)
            lo, hi = boot(sub, 'local', spec)
            wp = wild_p(sub, 'local', spec)
            rec = {'spec': spec, 'label': lab, 'articles': len(sub), 'editors': len({r['ed'] for r in sub}), 'ident': o,
                   'base': sum(r['local'] for r in natn) / len(natn),
                   'base_id': sum(r['local'] for r in idn) / len(idn) if idn else float('nan'),
                   'b': b, 'lo': lo, 'hi': hi, 'wild_p': wp}
            res['perwiki'].append(rec)
            p('%-14s %5d art %4d ed  ident %4d  base %.2f (ident %.2f)  %+6.2f [%+6.2f,%+6.2f]  wild p %.3f'
              % (lab, rec['articles'], rec['editors'], o, rec['base'], rec['base_id'], b, lo, hi, wp))
    # sensitivity of the pre-specified primary: cells whose topic is the fallback
    # ("no category found") pool unrelated articles, so drop them
    named = [r for r in rows if r['topic'] != 'none']
    bn = beta(named, 'local', 'ed x topic')
    lon, hin = boot(named, 'local', 'ed x topic')
    cn, on, en, _ = support(named, 'ed x topic')
    c_all, _, _, ids_all = support(rows, 'ed x topic')
    res['primary_named_topics'] = {'b': bn, 'lo': lon, 'hi': hin, 'wild_p': wild_p(named, 'local', 'ed x topic'),
                                   'cells': cn, 'articles': on, 'fallback_cells': c_all - cn}
    p('')
    p('Primary without fallback-topic cells: local/article %+.2f [%+.2f,%+.2f], wild p %.3f, %d cells / %d articles '
      '(%d of %d identifying cells were fallback cells)' % (bn, lon, hin, res['primary_named_topics']['wild_p'], cn, on,
                                                            c_all - cn, c_all))
    # trap 6: the same contrast with the Catalan-only topic classifier
    b6 = beta(rows, 'local', 'ed x topic', topic='topic_ca')
    lo6, hi6 = boot(rows, 'local', 'ed x topic', topic='topic_ca')
    c6, o6, e6, _ = support(rows, 'ed x topic', topic='topic_ca')
    nk = collections.Counter(r['wiki'] for r in rows)
    one = {w: sum(1 for r in rows if r['wiki'] == w and r['topic_ca'] == 'none') / nk[w] for w in nk}
    res['trap6'] = {'b': b6, 'lo': lo6, 'hi': hi6, 'cells': c6, 'articles': o6, 'fallback': one,
                    'wild_p': wild_p(rows, 'local', 'ed x topic', topic='topic_ca')}
    p('')
    p('Trap 6, Catalan-only topic classifier: local/article %+.2f [%+.2f,%+.2f], %d identifying cells / %d articles; '
      'fallback share %s' % (b6, lo6, hi6, c6, o6, ', '.join('%s %.0f%%' % (w, 100 * v) for w, v in sorted(one.items()))))
    p('')
    p('Topic classifier coverage (multilingual): fallback share / editor-topic cells / cells with both modes / articles in them')
    res['topic_cov'] = {}
    for w in ('ca', 'he', 'tr', 'id'):
        sub = [r for r in rows if r['wiki'] == w]
        c, o, ed, _ = support(sub, 'ed x topic')
        fb = sum(r['topic'] == 'none' for r in sub) / len(sub)
        ncell = len({cellkey(r, 'ed x topic', None) for r in sub})
        res['topic_cov'][w] = {'fallback': fb, 'cells': ncell, 'ident_cells': c, 'ident_articles': o, 'n': len(sub)}
        p('  %s  %.1f%%  %d  %d  %d of %d' % (w, 100 * fb, ncell, c, o, len(sub)))
    tag = SNAP + ('_with_redirects' if KEEP_REDIRECTS else '') + ('_augmented' if RULE == 'augmented' else '')
    json.dump(res, open(os.path.join(lib.RESULTS, 'rq2_%s.json' % tag), 'w', encoding='utf-8'), indent=1)
    lib.write_result('table4_5_rq2_%s.txt' % tag, out)
