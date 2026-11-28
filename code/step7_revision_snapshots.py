"""Step 7: locate fixed-age revisions of every sampled article.

    python step7_revision_snapshots.py <wiki> <dump_dir> [age_days]

For each yearly sample data/samples/cand_<wiki><year>.json this scans the
mediawiki_history dumps of that year and the following year and records, per
sampled article, the creation revision and the last revision saved within
`age_days` (default 180) of creation. Revision identifiers are stable across
dump releases, so any release covering the window can be used.

Output: data/snapshots/revisions_<wiki>.csv
  wiki, year, title, arm, page_id, create_rev, create_ts, age_rev, age_ts, n_revs_in_window
"""
import bz2, csv, datetime as dt, glob, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

E_ENTITY, E_TYPE, E_TS = 2, 3, 4
P_ID, P_TITLE, P_NS = 28, 30, 33
R_ID, R_PARENT = 60, 61


def ts(s):
    return dt.datetime.strptime(s[:19], '%Y-%m-%d %H:%M:%S')


def dump_path(dump_dir, wiki, year):
    hits = glob.glob(os.path.join(dump_dir, '*.%swiki.%d.tsv.bz2' % (wiki, year)))
    return hits[0] if hits else None


def main(wiki, dump_dir, age_days=180):
    age = dt.timedelta(days=age_days)
    want = {}            # (year, title) -> arm
    for f in sorted(glob.glob(os.path.join(lib.SAMPLES, 'cand_%s20*.json' % wiki))):
        year = int(os.path.basename(f)[len('cand_%s' % wiki):-5])
        for c in json.load(open(f, encoding='utf-8')):
            want[(year, c['title'])] = c['arm']
    years = sorted({y for y, _ in want})
    pages = {}           # page_id -> record
    for year in range(years[0], years[-1] + 2):
        path = dump_path(dump_dir, wiki, year)
        if path is None:
            print('missing dump for', wiki, year, flush=True)
            continue
        titles = {t for (y, t) in want if y == year}
        live = {pid: r for pid, r in pages.items() if r['create_dt'] + age >= dt.datetime(year, 1, 1)}
        for line in bz2.open(path, 'rt', encoding='utf-8', errors='replace'):
            p = line.rstrip('\n').split('\t')
            if len(p) < 78 or p[E_ENTITY] != 'revision':
                continue
            pid = p[P_ID]
            if (p[E_TYPE] == 'create' and p[P_NS] == '0' and p[R_PARENT] in ('0', '')
                    and p[P_TITLE] in titles and pid not in pages):
                t0 = ts(p[E_TS])
                rec = {'wiki': wiki, 'year': year, 'title': p[P_TITLE],
                       'arm': want[(year, p[P_TITLE])], 'page_id': pid,
                       'create_rev': p[R_ID], 'create_ts': p[E_TS][:19], 'create_dt': t0,
                       'age_rev': p[R_ID], 'age_ts': p[E_TS][:19], 'age_dt': t0,
                       'n_revs_in_window': 1}
                pages[pid] = rec
                live[pid] = rec
                continue
            r = live.get(pid)
            if r is None or p[R_ID] == r['create_rev']:
                continue
            t = ts(p[E_TS])
            if r['create_dt'] < t <= r['create_dt'] + age:
                r['n_revs_in_window'] += 1
                if t >= r['age_dt']:
                    r['age_dt'], r['age_rev'], r['age_ts'] = t, p[R_ID], p[E_TS][:19]
        print('%s %d: matched %d/%d sampled titles' % (wiki, year, sum(
            1 for r in pages.values() if r['year'] == year), len(titles)), flush=True)
    out_dir = os.path.join(lib.DATA, 'snapshots')
    os.makedirs(out_dir, exist_ok=True)
    cols = ['wiki', 'year', 'title', 'arm', 'page_id', 'create_rev', 'create_ts',
            'age_rev', 'age_ts', 'n_revs_in_window']
    with open(os.path.join(out_dir, 'revisions_%s.csv' % wiki), 'w', newline='',
              encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        for r in sorted(pages.values(), key=lambda r: (r['year'], r['title'])):
            w.writerow(r)
    print('wrote data/snapshots/revisions_%s.csv (%d articles)' % (wiki, len(pages)))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 180)
