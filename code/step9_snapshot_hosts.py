"""Step 9: per-article citation hosts for every snapshot.

    python step9_snapshot_hosts.py <wiki>

Reads the revision list of step 7 and the texts cached by step 8, and writes
data/snapshots/hosts_<wiki>.csv.gz with one row per (article, snapshot) and the
article's first 20 citation hosts in order. Any locality rule can then be
applied without re-reading wikitext; analysis_rq3_benchmark.py uses it for the
recall-corrected sensitivity analysis.
"""
import csv, gzip, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib
import estimators as A

CACHE = os.environ.get('WIKITEXT_DIR') or os.path.join(lib.DATA, 'wikitext_snapshots')


def main(wiki):
    revs = list(csv.DictReader(open(os.path.join(lib.DATA, 'snapshots', 'revisions_%s.csv' % wiki),
                                    encoding='utf-8')))
    keep = {}
    for r in revs:
        k = (r['year'], r['title'])
        if k not in keep or r['create_ts'] > keep[k]['create_ts']:
            keep[k] = r
    rt = json.load(open(os.path.join(CACHE, 'revtext_%s.json' % wiki), encoding='utf-8'))
    out = os.path.join(lib.DATA, 'snapshots', 'hosts_%s.csv.gz' % wiki)
    n = 0
    with gzip.open(out, 'wt', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['wiki', 'year', 'title', 'arm', 'snapshot', 'is_list', 'creation_bytes', 'kb',
                    'topic_cell', 'hosts'])
        for r in keep.values():
            is_list = lib.is_list(r['title'])
            ctext = rt.get(r['create_rev'], '')
            cbytes = len(ctext.encode('utf-8')) if ctext else ''
            for snap, txt in (('creation', ctext), ('age180', rt.get(r['age_rev'], ''))):
                if not txt:
                    continue
                h = A.extract_hosts(txt, wiki)
                w.writerow([wiki, r['year'], r['title'], r['arm'], snap, is_list, cbytes,
                            round(len(txt) / 1000.0, 4), lib.topic_cell(txt), ' '.join(h)])
                n += 1
    print('wrote data/snapshots/hosts_%s.csv.gz (%d article-snapshots)' % (wiki, n))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
