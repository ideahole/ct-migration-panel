"""Cross-release consistency of the census.

    python analysis_release_check.py <older migration_panel.csv>

Compares data/migration_panel.csv (built from the release in use) with a panel
built from an earlier release on every wiki-month present in both, and reports
the absolute and relative differences in page creations and CT page creations. Dump
releases rotate off the server after a few months; later releases reconstruct
the same history, differing only through deletions and suppressions recorded
in the meantime.
"""
import csv, os, statistics, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib


def load(p):
    return {(r['wiki'], r['year_month']): r for r in csv.DictReader(open(p, encoding='utf-8'))}


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    new, old = load(lib.PANEL), load(sys.argv[1])
    # The earlier panel counted every main-namespace page creation and every CT
    # page creation (redirects included); compare like with like.
    cx = {}
    for r in csv.DictReader(open(os.path.join(lib.DATA, 'scan_counters.csv'), encoding='utf-8')):
        if r['src_lang'] == '_ALL_':
            cx[(r['wiki'], r['year_month'])] = int(r['n_cx'])
    keys = sorted(set(new) & set(old))
    out = []
    for label, now, then in (('page creations', lambda k: int(new[k]['new_pages']), lambda k: int(old[k]['new_articles'])),
                             ('CT page creations', lambda k: cx.get(k, 0), lambda k: int(old[k]['translated_articles']))):
        d = [abs(now(k) - then(k)) for k in keys]
        rel = [abs(now(k) - then(k)) / max(then(k), 1) for k in keys]
        line = ('%s: %d wiki-months in both releases; |diff| median %g, max %d; '
                'relative median %.4f%%, max %.3f%%'
                % (label, len(keys), statistics.median(d), max(d),
                   100 * statistics.median(rel), 100 * max(rel)))
        print(line)
        out.append(line)
    lib.write_result('release_check.txt', out)
