"""RQ3: decomposition and benchmark tests at three article-age snapshots.

Data: per-article host lists of the yearly samples (data/snapshots/hosts_<wiki>.csv.gz,
step 9), creators (data/snapshots/creators_<wiki>.csv, step 1) and the census
(data/migration_panel.csv). Redirect creations (<= 100 bytes) and list pages are
excluded; counts use the proportional cap of lib.capped; the census CT share m_t
is computed over human (non-bot, non-anonymous) content creations, the
population the samples are drawn from.

For each edition and snapshot it reports, for Y0 versus 2025:
  * the exact decomposition of the change in the cohort local share y;
  * the migrant-locality benchmark (Proposition 5.3) calibrated so that the Y0
    state is a fixed point: the feasible prediction interval [min_s, max_s] of
    the 2025 fixed point, and the gaps G_hi = y1 - max and G_lo = y1 - min;
    verdict "above" (local share persisted beyond every prediction), "below"
    (fell beyond every prediction) or "inside";
  * the same interval when the map is iterated once a year along the observed
    annual (p_t, a_t) instead of assuming that 2025 sits at its fixed point;
  * the exploratory annual slope of y_t on m_t (Newey-West, lag 2).
Intervals: bootstrap that resamples editors within year and arm.

Environment: RULE=suffix|augmented (locality rule), UMODE=absolute|native (novel
foreign sources a constant share of all mass, or of non-migrant mass), DROPDB=1 (also drop
database-like pages: at least 10 citations, 80% or more from one host),
Y0=<year> (calibration year, default 2015), BOOTS (default 4000), DBOOTS
(dynamic-variant draws, default 1000).
"""
import collections, csv, gzip, json, math, os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

Y0 = int(os.environ.get('Y0', 2015))
Y1 = 2025
RULE = os.environ.get('RULE', 'suffix')
DROPDB = os.environ.get('DROPDB', '0') == '1'
BOOTS = int(os.environ.get('BOOTS', 4000))
DBOOTS = int(os.environ.get('DBOOTS', 1000))
POOL = os.environ.get('POOL', '0') == '1'
UMODE = os.environ.get('UMODE', 'absolute')   # 'native': novel foreign sources scale with non-migrant mass     # pool three-year endpoint cohorts (Y0..Y0+2 vs Y1-2..Y1)
EDITIONS = ('ca', 'he', 'tr')
SNAPS = ('creation', 'age180')
S_GRID = [i / 200 for i in range(1, 200)]          # s in (0, 1)
out = []


def p_(s=''):
    print(s, flush=True)
    out.append(s)


def labels():
    lab = collections.defaultdict(set)
    f = os.path.join(lib.DATA, 'domain_labels_top100.csv')
    if os.path.exists(f):
        for r in csv.DictReader(open(f, encoding='utf-8')):
            if r['local_authority'] == '1':
                lab[r['wiki']].add(r['domain'])
    return lab


def load():
    """(wiki, snapshot, year) -> {'cx': [(local, total, editor)], 'nat': [...]}"""
    lab = labels()
    d = collections.defaultdict(lambda: {'cx': [], 'nat': []})
    dropped = collections.Counter()
    for w in EDITIONS:
        cre = {}
        cf = os.path.join(lib.DATA, 'snapshots', 'creators_%s.csv' % w)
        if os.path.exists(cf):
            cre = {(r['year'], r['title']): r['editor'] for r in csv.DictReader(open(cf, encoding='utf-8'))}
        lt = lib.LOCAL[w]
        for r in csv.DictReader(gzip.open(os.path.join(lib.DATA, 'snapshots', 'hosts_%s.csv.gz' % w), 'rt', encoding='utf-8')):
            if r['is_list'] == '1':
                dropped['list'] += 1; continue
            if not r['creation_bytes'] or int(r['creation_bytes']) <= lib.REDIRECT_BYTES:
                dropped['redirect or no creation text'] += 1; continue
            h = r['hosts'].split() if r['hosts'] else []
            if DROPDB and len(h) >= 10 and max(collections.Counter(h).values()) >= 0.8 * len(h):
                dropped['database-like'] += 1; continue
            if RULE == 'augmented':
                loc = sum(1 for x in h if lib.is_local(x, lt) or x in lab[w])
            else:
                loc = sum(1 for x in h if lib.is_local(x, lt))
            lc, tc = lib.capped(loc, len(h))
            ed = cre.get((r['year'], r['title']), 'u:' + r['title'])
            arm = 'cx' if r['arm'] == 'cx' else 'nat'
            d[(w, r['snapshot'], int(r['year']))][arm].append((lc, tc, ed))
    return d, dropped


def census(groups=None):
    """CT share of human content articles per (wiki, year); with groups, also per
    (wiki, group label) pooled over the group's years."""
    ann = collections.defaultdict(lambda: [0, 0])
    for r in csv.DictReader(open(lib.PANEL, encoding='utf-8')):
        k = (r['wiki'], int(r['year_month'][:4]))
        ann[k][0] += int(r['human_articles'])
        ann[k][1] += int(r['human_translated'])
    out = {k: v[1] / v[0] for k, v in ann.items() if v[0]}
    for lab, ys in (groups or {}).items():
        for w in EDITIONS:
            n = sum(ann[(w, y)][0] for y in ys); t = sum(ann[(w, y)][1] for y in ys)
            out[(w, lab)] = t / n
    return out


def benchmark_slope(y0, p0, a0):
    """Displacement dy/dp implied by the calibrated benchmark at the calibration
    point (numerical derivative of the fixed point), over feasible s."""
    v = []
    for s, u in feasible(y0, p0, a0, [p0, min(1.0, p0 + 1e-4)]):
        h = 1e-4
        v.append((eq_general(p0 + h, a0, s, U(p0 + h, u)) - eq_general(p0, a0, s, U(p0, u))) / h)
    return (min(v), max(v)) if v else None


def U(p, par):
    """Novel-foreign share of new mass: a constant share of all mass (UMODE=absolute,
    the paper's benchmark), or a constant share v of the non-migrant mass
    (UMODE=native), u = v (1 - p)."""
    return par * (1 - p) if UMODE == 'native' else par


def structure(d, m):
    if not d['cx'] or not d['nat']:
        return None
    Lx = sum(a for a, _, _ in d['cx']); Tx = sum(t for _, t, _ in d['cx'])
    Ln = sum(a for a, _, _ in d['nat']); Tn = sum(t for _, t, _ in d['nat'])
    if Tx == 0 or Tn == 0:
        return None
    tx, tn = Tx / len(d['cx']), Tn / len(d['nat'])
    p = m * tx / (m * tx + (1 - m) * tn)
    a, b = Lx / Tx, Ln / Tn
    return p, a, b, p * a + (1 - p) * b


def F(y, p, a, s, u):
    return (1 - p - u) * y / (1 - s + s * y) + p * a


def eq_general(p, a, s, u):
    B = p + u - s - s * p * a
    if p * a <= 0:
        return max(0.0, -B / s)
    return (-B + math.sqrt(B * B + 4 * s * p * a * (1 - s))) / (2 * s)


def calibrate_u(y0, p0, a0, s):
    """The parameter that makes (y0, p0, a0) a fixed point: u itself, or v for UMODE=native."""
    if y0 <= 0:
        return None
    keep = (y0 - p0 * a0) * (1 - s + s * y0) / y0          # = 1 - p0 - u0
    return 1 - keep / (1 - p0) if UMODE == 'native' else 1 - p0 - keep


def feasible(y0, p0, a0, plist):
    res = []
    for s in S_GRID:
        u = calibrate_u(y0, p0, a0, s)
        if u is None or u < 0 or u >= 1 or any(U(q, u) + q > 1 for q in plist):
            continue
        res.append((s, u))
    return res


def prediction_range(y0, p0, a0, p1, a1):
    fs = feasible(y0, p0, a0, [p0, p1])
    if not fs:
        return None
    pr = [(eq_general(p1, a1, s, U(p1, u)), s) for s, u in fs]
    return min(pr), max(pr)


def dynamic_range(path):
    """path: [(p_t, a_t, y_t)] for t = Y0..Y1; iterate F yearly from y_Y0."""
    y0, p0, a0 = path[0][2], path[0][0], path[0][1]
    fs = feasible(y0, p0, a0, [q for q, _, _ in path])
    if not fs:
        return None
    preds = []
    for s, u in fs:
        y = y0
        for q, a, _ in path[1:]:
            y = F(y, q, a, s, U(q, u))
        preds.append(y)
    return min(preds), max(preds)


def contrast(d0, d1, m0, m1):
    s0, s1 = structure(d0, m0), structure(d1, m1)
    if not (s0 and s1):
        return None
    p0, a0, b0, y0 = s0
    p1, a1, b1, y1 = s1
    pb = (p0 + p1) / 2
    gap = ((a0 - b0) + (a1 - b1)) / 2
    pr = prediction_range(y0, p0, a0, p1, a1)
    e = {'y0': y0, 'y1': y1, 'p0': p0, 'p1': p1, 'a0': a0, 'a1': a1, 'b0': b0, 'b1': b1,
         'dy': y1 - y0, 'dp': p1 - p0, 'exposure': gap * (p1 - p0), 'imported': pb * (a1 - a0),
         'noncx': (1 - pb) * (b1 - b0), 'pred_ff': max(0.0, y0 - (p1 - p0)),
         # mechanical mixing: imports at their measured locality, native arm unchanged
         'mix': p1 * a1 + (1 - p1) * b0, 'G_mix': y1 - (p1 * a1 + (1 - p1) * b0)}
    if pr:
        (lo, slo), (hi, shi) = pr
        e.update({'pred_min': lo, 'pred_max': hi, 's_at_min': slo, 's_at_max': shi,
                  'G_hi': y1 - hi, 'G_lo': y1 - lo})
    return e


def resample(d, rnd):
    """Resample editors with replacement within each arm."""
    outd = {}
    for arm, v in d.items():
        g = collections.defaultdict(list)
        for x in v:
            g[x[2]].append(x)
        keys = list(g)
        s = []
        for _ in keys:
            s.extend(g[keys[rnd.randrange(len(keys))]])
        outd[arm] = s
    return outd


def ols(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return b, [y - (my - b * mx) - b * x for x, y in zip(xs, ys)], sxx, mx


def hac_slope(xs, ys, L=2):
    b, res, sxx, mx = ols(xs, ys)
    u = [(x - mx) * e for x, e in zip(xs, res)]
    S = sum(v * v for v in u)
    for l in range(1, L + 1):
        S += 2 * (1 - l / (L + 1)) * sum(u[i] * u[i - l] for i in range(l, len(u)))
    return b, math.sqrt(S) / sxx


KEYS = ('dy', 'dp', 'exposure', 'imported', 'noncx', 'G_hi', 'G_lo', 'y1', 'pred_min', 'pred_max', 'mix', 'G_mix',
        'a0', 'a1', 'b0', 'b1')


def q(v, a):
    v = sorted(v)
    return v[int(a * len(v))] if v else float('nan')


def verdict(G_hi_ci, G_lo_ci):
    if G_hi_ci[0] > 0:
        return 'above'
    if G_lo_ci[1] < 0:
        return 'below'
    return 'inside'


if __name__ == '__main__':
    data, dropped = load()
    groups = {'G0': (Y0, Y0 + 1, Y0 + 2), 'G1': (Y1 - 2, Y1 - 1, Y1)} if POOL else {}
    m = census(groups)
    for w in EDITIONS:                       # pooled endpoint cohorts
        for snap in SNAPS:
            for lab, ys in groups.items():
                if all((w, snap, y) in data for y in ys):
                    data[(w, snap, lab)] = {arm: [x for y in ys for x in data[(w, snap, y)][arm]]
                                            for arm in ('cx', 'nat')}
    E0, E1 = ('G0', 'G1') if POOL else (Y0, Y1)
    tag = RULE + ('_dropdb' if DROPDB else '') + ('_y%d' % Y0 if Y0 != 2015 else '') + ('_pooled' if POOL else '') \
        + ('_unative' if UMODE == 'native' else '')
    res = {'meta': {'rule': RULE, 'dropdb': DROPDB, 'Y0': Y0, 'pooled': POOL, 'umode': UMODE, 'dropped': dict(dropped)}}
    p_('=' * 100)
    p_('RQ3 %s vs %s%s, rule=%s, dropdb=%s; dropped: %s' % (Y0, Y1, ' (pooled three-year endpoints)' if POOL else '',
                                                          RULE, DROPDB, dict(dropped)))
    p_('=' * 100)
    pp = lambda v: 100 * v
    years = list(range(Y0, Y1 + 1))
    for w in EDITIONS:
        for snap in SNAPS:
            k0, k1 = (w, snap, E0), (w, snap, E1)
            if k0 not in data or k1 not in data:
                continue
            est = contrast(data[k0], data[k1], m[(w, E0)], m[(w, E1)])
            if est is None:
                continue
            bsl = benchmark_slope(est['y0'], est['p0'], est['a0'])
            if bsl:
                est['bench_slope'] = list(bsl)
            est['mix_slope'] = est['a0'] - est['b0']
            rnd = random.Random(23)
            bs = collections.defaultdict(list)
            for _ in range(BOOTS):
                e = contrast(resample(data[k0], rnd), resample(data[k1], rnd), m[(w, E0)], m[(w, E1)])
                if e:
                    for kk in KEYS:
                        if kk in e:
                            bs[kk].append(e[kk])
            ci = {kk: (q(v, .025), q(v, .975)) for kk, v in bs.items()}
            dyn = None
            if not POOL and all((w, snap, y) in data for y in years):
                def path(dd):
                    pt = []
                    for y in years:
                        s = structure(dd[y], m[(w, y)])
                        if not s:
                            return None
                        pt.append((s[0], s[1], s[3]))
                    return pt
                base = {y: data[(w, snap, y)] for y in years}
                pth = path(base)
                dr = dynamic_range(pth) if pth else None
                if dr:
                    rnd2 = random.Random(29)
                    gh, gl = [], []
                    for _ in range(DBOOTS):
                        ph = path({y: resample(base[y], rnd2) for y in years})
                        if not ph:
                            continue
                        r2 = dynamic_range(ph)
                        if r2:
                            gh.append(ph[-1][2] - r2[1]); gl.append(ph[-1][2] - r2[0])
                    dyn = {'pred_min': dr[0], 'pred_max': dr[1], 'G_hi': pth[-1][2] - dr[1], 'G_lo': pth[-1][2] - dr[0],
                           'G_hi_ci': [q(gh, .025), q(gh, .975)], 'G_lo_ci': [q(gl, .025), q(gl, .975)]}
            pts = []
            for y in range(2015, Y1 + 1):
                if (w, snap, y) in data:
                    s = structure(data[(w, snap, y)], m[(w, y)])
                    if s:
                        pts.append((m[(w, y)], s[3], s[0], s[2], y, s[1]))
            slope = spill = None
            if len(pts) >= 5:
                b, se = hac_slope([x[0] for x in pts], [x[1] for x in pts])
                slope = {'slope': b, 'lo': b - 1.96 * se, 'hi': b + 1.96 * se, 'n': len(pts)}
                # spillover: does the native arm's local share move with the CT mass share?
                b, se = hac_slope([x[2] for x in pts], [x[3] for x in pts])
                spill = {'slope': b, 'lo': b - 1.96 * se, 'hi': b + 1.96 * se, 'n': len(pts)}
                # the same slope net of a linear year trend (Frisch-Waugh-Lovell)
                yrs = [float(x[4]) for x in pts]
                rp = ols(yrs, [x[2] for x in pts])[1]
                rb = ols(yrs, [x[3] for x in pts])[1]
                bt, set_ = hac_slope(rp, rb)
                spill.update({'trend_slope': bt, 'trend_lo': bt - 1.96 * set_, 'trend_hi': bt + 1.96 * set_})
            v_eq = verdict(ci['G_hi'], ci['G_lo']) if 'G_hi' in ci else 'n/a'
            v_mix = verdict(ci['G_mix'], ci['G_mix'])
            v_dyn = verdict(dyn['G_hi_ci'], dyn['G_lo_ci']) if dyn else 'n/a'
            key = '%s|%s' % (w, snap)
            res[key] = {'est': est, 'ci': ci, 'dynamic': dyn, 'slope': slope, 'spillover': spill,
                        'annual': [{'year': x[4], 'm': x[0], 'y': x[1], 'p': x[2], 'a': x[5], 'b': x[3]} for x in pts],
                        'verdict_eq': v_eq, 'verdict_dyn': v_dyn, 'verdict_mix': v_mix,
                        'n': [len(data[k0]['cx']), len(data[k0]['nat']), len(data[k1]['cx']), len(data[k1]['nat'])]}
            p_('%-13s n=%s' % (key, res[key]['n']))
            p_('   y %.1f -> %.1f  dy %+.1f [%+.1f,%+.1f]  dp %+.1f [%+.1f,%+.1f]  a %.3f->%.3f  b %.3f->%.3f'
               % (pp(est['y0']), pp(est['y1']), pp(est['dy']), pp(ci['dy'][0]), pp(ci['dy'][1]),
                  pp(est['dp']), pp(ci['dp'][0]), pp(ci['dp'][1]), est['a0'], est['a1'], est['b0'], est['b1']))
            p_('   exposure %+.1f [%+.1f,%+.1f]  CT comp %+.1f [%+.1f,%+.1f]  non-CT %+.1f [%+.1f,%+.1f]'
               % tuple(x for kk in ('exposure', 'imported', 'noncx') for x in (pp(est[kk]), pp(ci[kk][0]), pp(ci[kk][1]))))
            if 'pred_max' in est:
                p_('   equilibrium prediction [%.1f, %.1f]  G_hi %+.1f [%+.1f,%+.1f]  G_lo %+.1f [%+.1f,%+.1f]  -> %s'
                   % (pp(est['pred_min']), pp(est['pred_max']), pp(est['G_hi']), pp(ci['G_hi'][0]), pp(ci['G_hi'][1]),
                      pp(est['G_lo']), pp(ci['G_lo'][0]), pp(ci['G_lo'][1]), v_eq))
            if dyn:
                p_('   dynamic prediction     [%.1f, %.1f]  G_hi %+.1f [%+.1f,%+.1f]  G_lo %+.1f [%+.1f,%+.1f]  -> %s'
                   % (pp(dyn['pred_min']), pp(dyn['pred_max']), pp(dyn['G_hi']), pp(dyn['G_hi_ci'][0]), pp(dyn['G_hi_ci'][1]),
                      pp(dyn['G_lo']), pp(dyn['G_lo_ci'][0]), pp(dyn['G_lo_ci'][1]), v_dyn))
            p_('   mechanical mixing %.1f  y1 - mix %+.1f [%+.1f,%+.1f]  -> %s;  implied dy/dp: mixing %+.2f, benchmark %s'
               % (pp(est['mix']), pp(est['G_mix']), pp(ci['G_mix'][0]), pp(ci['G_mix'][1]), v_mix, est['mix_slope'],
                  '[%+.2f, %+.2f]' % tuple(est['bench_slope']) if 'bench_slope' in est else 'n/a'))
            if slope:
                p_('   annual slope y~m %+.2f [%+.2f,%+.2f] (%d years)' % (slope['slope'], slope['lo'], slope['hi'], slope['n']))
                p_('   annual slope b~p %+.2f [%+.2f,%+.2f] (native-arm local share on CT mass share); '
                   'net of a linear trend %+.2f [%+.2f,%+.2f]'
                   % (spill['slope'], spill['lo'], spill['hi'], spill['trend_slope'], spill['trend_lo'], spill['trend_hi']))
    os.makedirs(lib.RESULTS, exist_ok=True)
    json.dump(res, open(os.path.join(lib.RESULTS, 'rq3_%s.json' % tag), 'w', encoding='utf-8'), indent=1)
    lib.write_result('table6_rq3_%s.txt' % tag, out)
