"""Step 11: fixed-age snapshots of the within-editor (RQ2) sample.

    python step11_we2_snapshots.py <dump_dir>

For every article of data/samples/cand_<wiki>WE2.json (2023 creations) this
locates the creation revision and the last revision within 180 days of creation
in the 2023 and 2024 dumps, fetches both by revision identifier through the
public API, and writes data/snapshots/we2_features.csv.gz with, per article and
snapshot: wiki, editor code, arm, creation size in bytes, local / non-local /
total citations, length, topic cell, the list-page flag, the revision identifier
and the article's citation hosts in order (so any locality rule can be applied). Pages whose creation
revision has at most 100 bytes are redirects and are flagged (is_redirect).
"""
import bz2, csv, datetime as dt, glob, gzip, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib
import estimators as A
import step8_fetch_snapshots as S8

E_ENTITY, E_TYPE, E_TS, P_ID, P_TITLE, P_NS, R_ID, R_PARENT, R_BYTES = 2, 3, 4, 28, 30, 33, 60, 61, 65
AGE = dt.timedelta(days=180)

# The topic classifier as first written (trap 6): Catalan infobox and category
# prefixes only, so on other editions it falls through to a single default.
import re
_TPL_CA = re.compile(r'\{\{\s*(Infotaula[^|}\n]*)', re.I)
_CAT_CA = re.compile(r'\[\[\s*(?:Categoria|Category)\s*:\s*([^\]|]+)', re.I)


def topic_cell_catalan_only(text):
    m = _TPL_CA.search(text)
    if m:
        return 'tpl:' + re.sub(r'\s+', ' ', m.group(1)).strip().lower()[:40]
    for c in _CAT_CA.findall(text):
        c = c.strip().lower()
        if not re.search(r'\d', c):
            return 'cat:' + c[:40]
    return 'none'


def ts(s):
    return dt.datetime.strptime(s[:19], '%Y-%m-%d %H:%M:%S')


def locate(wiki, dump_dir, cand):
    titles = {c['title'] for c in cand}
    pages = {}
    for year in (2023, 2024):
        path = glob.glob(os.path.join(dump_dir, '*.%swiki.%d.tsv.bz2' % (wiki, year)))[0]
        for line in bz2.open(path, 'rt', encoding='utf-8', errors='replace'):
            p = line.rstrip('\n').split('\t')
            if len(p) < 78 or p[E_ENTITY] != 'revision':
                continue
            if (year == 2023 and p[E_TYPE] == 'create' and p[P_NS] == '0' and p[R_PARENT] in ('0', '')
                    and p[P_TITLE] in titles):
                old = pages.get(p[P_TITLE])
                if old is not None:
                    pages.pop(old['page_id_key'], None)
                t0 = ts(p[E_TS])
                rec = {'title': p[P_TITLE], 'page_id': p[P_ID], 'create_rev': p[R_ID], 'create_dt': t0,
                       'bytes': int(p[R_BYTES] or 0), 'age_rev': p[R_ID], 'age_dt': t0,
                       'page_id_key': 'pid:' + p[P_ID]}
                pages[p[P_TITLE]] = rec
                pages['pid:' + p[P_ID]] = rec
                continue
            r = pages.get('pid:' + p[P_ID])
            if r is None or p[R_ID] == r['create_rev']:
                continue
            t = ts(p[E_TS])
            if r['create_dt'] < t <= r['create_dt'] + AGE and t >= r['age_dt']:
                r['age_dt'], r['age_rev'] = t, p[R_ID]
        print('  %s %d scanned' % (wiki, year), flush=True)
    return {k: v for k, v in pages.items() if not k.startswith('pid:')}


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    out = []
    for w in ('ca', 'he', 'tr', 'id'):
        cand = json.load(open(os.path.join(lib.SAMPLES, 'cand_%sWE2.json' % w), encoding='utf-8'))
        loc = locate(w, sys.argv[1], cand)
        cache = S8.fetch(w, [r['create_rev'] for r in loc.values()] + [r['age_rev'] for r in loc.values()])
        lt = lib.LOCAL[w]
        seen = set()
        for c in cand:
            r = loc.get(c['title'])
            if r is None or (c['title'], c['arm']) in seen:
                continue
            seen.add((c['title'], c['arm']))
            for snap, rid in (('creation', r['create_rev']), ('age180', r['age_rev'])):
                txt = cache.get(rid, '')
                if not txt:
                    continue
                h = A.extract_hosts(txt, w)
                loc_n = sum(1 for x in h if lib.is_local(x, lt))
                out.append({'wiki': w, 'title': c['title'], 'editor': c['editor'], 'arm': c['arm'],
                            'snapshot': snap, 'creation_bytes': r['bytes'],
                            'is_redirect': int(r['bytes'] <= 100),
                            'is_list': lib.is_list(c['title']),
                            'local': loc_n, 'total': len(h), 'kb': round(len(txt) / 1000.0, 4),
                            'topic_cell': lib.topic_cell(txt),
                            'topic_cell_catalan_only': topic_cell_catalan_only(txt),
                            'rev_id': rid, 'hosts': ' '.join(h)})
        print('%s: %d of %d sampled articles located' % (w, len(loc), len({c['title'] for c in cand})), flush=True)
    cols = ['wiki', 'title', 'editor', 'arm', 'snapshot', 'creation_bytes', 'is_redirect', 'is_list',
            'local', 'total', 'kb', 'topic_cell', 'topic_cell_catalan_only', 'rev_id', 'hosts']
    os.makedirs(os.path.join(lib.DATA, 'snapshots'), exist_ok=True)
    with gzip.open(os.path.join(lib.DATA, 'snapshots', 'we2_features.csv.gz'), 'wt', newline='',
                   encoding='utf-8') as fh:
        wr = csv.DictWriter(fh, fieldnames=cols)
        wr.writeheader(); wr.writerows(out)
    print('wrote data/snapshots/we2_features.csv.gz (%d rows)' % len(out))
