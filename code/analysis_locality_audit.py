"""Expanded audit of the locality rule on the 100 highest-mass domains per edition.

    python analysis_locality_audit.py            # report (needs labels)
    python analysis_locality_audit.py --list     # print unlabelled top domains

Masses come from the fixed-age snapshots (data/snapshots/hosts_<wiki>.csv.gz,
creation and 180-day revisions pooled). Labels are in
data/domain_labels_top100.csv (wiki, domain, local_authority, note). The report
gives mass-weighted precision and recall of the rule overall, by arm (CT vs
native), and by period (2015-2019 vs 2020-2025), so that differential error by
article type or year is visible.
"""
import collections, csv, gzip, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

TOP = 100
EDS = ('ca', 'he', 'tr', 'id')
out = []


def p(s=''):
    print(s, flush=True)
    out.append(s)


def masses(w):
    """Citation mass per (domain, arm, period) in the creation and 180-day snapshots
    (first 20 citations of each non-list article)."""
    f = os.path.join(lib.DATA, 'snapshots', 'hosts_%s.csv.gz' % w)
    if not os.path.exists(f):
        return None
    m = collections.Counter()
    for r in csv.DictReader(gzip.open(f, 'rt', encoding='utf-8')):
        if r['snapshot'] not in ('creation', 'age180') or r['is_list'] == '1' or not r['hosts']:
            continue
        period = 'early' if int(r['year']) <= 2019 else 'late'
        for x in r['hosts'].split()[:lib.CAP]:
            m[(x, r['arm'], period)] += 1
    return m


def labels():
    f = os.path.join(lib.DATA, 'domain_labels_top100.csv')
    if not os.path.exists(f):
        return {}
    return {(r['wiki'], r['domain']): int(r['local_authority'])
            for r in csv.DictReader(open(f, encoding='utf-8'))}


def pr(mass, top, lab, w):
    flagged = sum(mass[d] for d in top if lib.is_local(d, lib.LOCAL[w]))
    tp = sum(mass[d] for d in top if lib.is_local(d, lib.LOCAL[w]) and lab.get((w, d)))
    true = sum(mass[d] for d in top if lab.get((w, d)))
    return (tp / flagged if flagged else float('nan'),
            tp / true if true else float('nan'), true)


if __name__ == '__main__':
    lab = labels()
    js = {}
    for w in EDS:
        m = masses(w)
        if m is None:
            continue
        tot = collections.Counter()
        for (d, arm, per), n in m.items():
            tot[d] += n
        top = [d for d, _ in tot.most_common(TOP)]
        if '--list' in sys.argv:
            for d in top:
                if (w, d) not in lab:
                    print('%s,%s,%d,%d' % (w, d, tot[d], int(lib.is_local(d, lib.LOCAL[w]))))
            continue
        cover = sum(tot[d] for d in top) / sum(tot.values())
        js[w] = {'cover': cover}
        p('%s: top-%d domains cover %.0f%% of citation mass; %d labelled'
          % (w, TOP, 100 * cover, sum(1 for d in top if (w, d) in lab)))
        for name, sel in (('all', lambda a, q: True), ('CT arm', lambda a, q: a == 'cx'),
                          ('native arm', lambda a, q: a == 'nat'),
                          ('2015-2019', lambda a, q: q == 'early'),
                          ('2020-2025', lambda a, q: q == 'late')):
            mm = collections.Counter()
            for (d, arm, per), n in m.items():
                if sel(arm, per):
                    mm[d] += n
            prec, rec, true = pr(mm, top, lab, w)
            js[w][name] = [prec, rec, true]
            p('   %-11s precision %.2f  recall %.2f  (labelled-local mass %d)' % (name, prec, rec, true))
    if '--list' not in sys.argv:
        json.dump(js, open(os.path.join(lib.RESULTS, 'locality_audit.json'), 'w', encoding='utf-8'), indent=1)
        lib.write_result('table3_top100_audit.txt', out)
