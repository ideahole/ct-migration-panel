"""Step 6: aggregate mainspace revert counts by editor stratum.

Scans one mediawiki_history dump per edition and writes the small aggregate
table the enforcement analysis consumes, so that table can be regenerated
without re-reading the dumps.

    python step6_scan_enforcement.py <dump.bz2>=<wiki> [...]

Output: data/enforcement_strata.csv  (wiki, stratum, revisions, reverted)

Column indices are for the 2026-06 mediawiki_history TSV (78 fields).
"""
import bz2, collections, csv, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

E_ENTITY, P_NS, R_REVERTED = 2, 33, 72
ANON, BOT_H, BOT_C, REVCOUNT = 19, 14, 15, 27

BUCKETS = ['anon', 'reg:0-99', 'reg:100-999', 'reg:1k-10k', 'reg:10k+', 'bot']


def bucket(p):
    """Editor stratum. Anonymous first, then bot flags, then edit-count bands."""
    if p[ANON] == 'true':
        return 'anon'
    if p[BOT_H] not in ('', 'false') or p[BOT_C] not in ('', 'false'):
        return 'bot'
    try:
        n = int(p[REVCOUNT])
    except ValueError:
        return 'reg:na'
    if n < 100:
        return 'reg:0-99'
    if n < 1000:
        return 'reg:100-999'
    if n < 10000:
        return 'reg:1k-10k'
    return 'reg:10k+'


def scan(path):
    C = collections.Counter()
    for line in bz2.open(path, 'rt', encoding='utf-8', errors='replace'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 78 or p[E_ENTITY] != 'revision' or p[P_NS] != '0':
            continue
        b = bucket(p)
        C[(b, 'n')] += 1
        if p[R_REVERTED] == 'true':
            C[(b, 'r')] += 1
    return C


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    os.makedirs(lib.DATA, exist_ok=True)
    outp = os.path.join(lib.DATA, 'enforcement_strata.csv')
    rows = []
    for spec in sys.argv[1:]:
        path, wiki = spec.rsplit('=', 1)
        C = scan(path)
        for b in BUCKETS:
            rows.append({'wiki': wiki, 'stratum': b,
                         'revisions': C[(b, 'n')], 'reverted': C[(b, 'r')]})
        print('scanned %s: %s revisions' % (wiki, format(sum(C[(b, 'n')] for b in BUCKETS), ',')),
              flush=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=['wiki', 'stratum', 'revisions', 'reverted'])
        w.writeheader()
        w.writerows(rows)
    print('wrote data/enforcement_strata.csv (%d rows)' % len(rows))
