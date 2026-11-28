"""Build the cross-lingual migration panel from Wikimedia mediawiki_history dumps.

    python step1_build_panel.py <dump.bz2>=<wiki> [...]

Writes the two released census tables plus the raw counters they aggregate:

    data/migration_panel.csv    one row per wiki-month
    data/migration_sources.csv  one row per wiki-month-source-language
    data/scan_counters.csv      the raw long-format counters

The denominator trap: every edit carries event_type='create' on a revision, so
article creations additionally require revision_parent_id == 0. Omitting that
condition inflates the denominator by more than an order of magnitude.

Column indices verified against 2026-06 mediawiki_history TSV (78 cols).
"""
import sys, bz2, re, csv, collections, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
from lib import DATA

E_ENTITY, E_TYPE, E_TS, E_COMMENT = 2, 3, 4, 5
P_TITLE, P_NS = 30, 33
R_PARENT, R_REVERTED, R_ISREVERT, TAGS = 61, 72, 75, 77
E_USER, BOT_H, BOT_C, ANON, R_BYTES = 6, 14, 15, 19, 65
REDIRECT_BYTES = 100
CREATORS = None      # filled in __main__ when sample files are present

SRC = re.compile(r'\[\[:([a-z][a-z\-]*):Special:Redirect/revision/(\d+)\|')
SRC_LOOSE = re.compile(r'\[\[:([a-z][a-z\-]*):')

def scan(path, wiki):
    rows = collections.defaultdict(lambda: collections.Counter())
    op = bz2.open(path, 'rt', encoding='utf-8', errors='replace')
    n_lines = n_bad = 0
    for line in op:
        p = line.rstrip('\n').split('\t')
        n_lines += 1
        if len(p) < 78:
            n_bad += 1; continue
        if p[E_ENTITY] != 'revision':
            continue
        ts = p[E_TS]
        if len(ts) < 7:
            continue
        ym = ts[:7]                                   # YYYY-MM
        tags = p[TAGS]
        is_cx = 'contenttranslation' in tags
        heavy_mt = 'contenttranslation-high-unmodified-mt-text' in tags
        reverted = (p[R_REVERTED] == 'true')

        # --- enforcement baseline: all mainspace revisions ---
        if p[P_NS] == '0':
            k = (wiki, '_ALL_', ym)
            rows[k]['rev_total'] += 1
            if reverted: rows[k]['rev_reverted'] += 1
            if is_cx:
                rows[k]['rev_cx'] += 1
                if reverted: rows[k]['rev_cx_reverted'] += 1

        # --- migration numerator/denominator: NEW mainspace articles only ---
        # TRAP: every edit is event_type='create' on a revision;
        #       article creations require revision_parent_id == 0.
        if not (p[E_TYPE] == 'create' and p[P_NS] == '0' and p[R_PARENT] in ('0', '')):
            continue
        a = rows[(wiki, '_ALL_', ym)]
        try:
            nbytes = int(p[R_BYTES] or 0)
        except ValueError:
            nbytes = 0
        # A creation of at most 100 bytes is almost always a redirect (validated on
        # the sampled creation revisions: 98.8-99.8% of redirects caught, about 1%
        # of other pages misclassified); such pages are not articles.
        content = nbytes > REDIRECT_BYTES
        human = (p[ANON] != 'true' and p[BOT_H] in ('', 'false') and p[BOT_C] in ('', 'false'))
        a['n_new_ns0'] += 1
        a['n_content'] += content
        a['n_human_content'] += content and human
        if CREATORS is not None and human and (wiki, ts[:4], p[P_TITLE]) in CREATORS['want']:
            CREATORS['got'][(wiki, ts[:4], p[P_TITLE])] = p[E_USER]
        if not is_cx:
            continue
        a['n_cx'] += 1
        a['n_cx_content'] += content
        a['n_cx_human_content'] += content and human
        mm = SRC.search(p[E_COMMENT]) or SRC_LOOSE.search(p[E_COMMENT])
        src = mm.group(1) if mm else '_UNKNOWN_'
        k = (wiki, src, ym)
        rows[k]['n_cx'] += 1
        if reverted: rows[k]['n_cx_reverted'] += 1
        if heavy_mt: rows[k]['n_cx_heavy_mt'] += 1
    op.close()
    return rows, n_lines, n_bad


def release_tables(allrows):
    """Aggregate the raw scan counters into the two released census tables."""
    panel, sources, month_tot = [], [], collections.Counter()
    for (wiki, src, ym), c in allrows.items():
        if src != '_ALL_':
            month_tot[(wiki, ym)] += c['n_cx']
    for (wiki, src, ym), c in sorted(allrows.items()):
        if src == '_ALL_':
            n, t = c['n_content'], c['n_cx_content']
            rev, rvd = c['rev_total'], c['rev_reverted']
            panel.append([wiki, ym, c['n_new_ns0'], n, t, round(t / n, 6) if n else '',
                          c['n_human_content'], c['n_cx_human_content'],
                          rev, rvd, round(rvd / rev, 6) if rev else ''])
        else:
            tot = month_tot[(wiki, ym)]
            sources.append([wiki, ym, src, c['n_cx'],
                            round(c['n_cx'] / tot, 6) if tot else ''])
    return panel, sources


def write_csv(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    print('wrote %s  (%s rows)' % (path, format(len(rows), ',')))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    allrows = collections.defaultdict(lambda: collections.Counter())
    # creators of the yearly-sample articles, recorded as opaque per-edition codes
    import glob, json
    want = set()
    for f in glob.glob(os.path.join(DATA, 'samples', 'cand_*20[0-9][0-9].json')):
        b = os.path.basename(f)[5:-5]
        for c in json.load(open(f, encoding='utf-8')):
            want.add((b[:-4], b[-4:], c['title']))
    CREATORS = {'want': want, 'got': {}}
    for spec in sys.argv[1:]:
        path, wiki = spec.rsplit('=', 1)
        r, n, bad = scan(path, wiki)
        for k, v in r.items():
            allrows[k].update(v)
        print('  scanned %-22s wiki=%-4s lines=%9s malformed=%d'
              % (path, wiki, format(n, ','), bad), flush=True)

    os.makedirs(DATA, exist_ok=True)
    panel, sources = release_tables(allrows)
    write_csv(os.path.join(DATA, 'migration_panel.csv'),
              ['wiki', 'year_month', 'new_pages', 'new_articles', 'translated_articles',
               'migration_rate_m', 'human_articles', 'human_translated',
               'revisions', 'reverted_revisions', 'revert_rate'],
              panel)
    by_wiki = collections.defaultdict(dict)
    for (w, y, t), u in CREATORS['got'].items():
        by_wiki[w][(y, t)] = u
    for w, d in by_wiki.items():
        code = {u: 'e%05d' % i for i, u in enumerate(sorted(set(d.values())), 1)}
        os.makedirs(os.path.join(DATA, 'snapshots'), exist_ok=True)
        write_csv(os.path.join(DATA, 'snapshots', 'creators_%s.csv' % w), ['wiki', 'year', 'title', 'editor'],
                  [[w, y, t, code[u]] for (y, t), u in sorted(d.items())])
    write_csv(os.path.join(DATA, 'migration_sources.csv'),
              ['wiki', 'year_month', 'source_lang', 'translated_articles',
               'source_share'], sources)

    # The raw long-format counters are kept alongside, since they carry the
    # heavy-machine-translation tag counts and the CT-only revert counts that
    # the two release tables do not.
    cols = ['n_new_ns0', 'n_content', 'n_human_content', 'n_cx', 'n_cx_content',
            'n_cx_human_content', 'n_cx_reverted', 'n_cx_heavy_mt',
            'rev_total', 'rev_reverted', 'rev_cx', 'rev_cx_reverted']
    write_csv(os.path.join(DATA, 'scan_counters.csv'),
              ['wiki', 'src_lang', 'year_month'] + cols,
              [[w, s, y] + [allrows[(w, s, y)][c] for c in cols]
               for (w, s, y) in sorted(allrows)])
