"""Step 5: derive the per-article feature table and the citation-audit tables.

Reads the fetched wikitext caches plus the sampled candidate lists, applies the
citation extractor and the locality / topic rules, and writes three small files
that every analysis in this package consumes:

    data/article_features.csv.gz  one row per sampled article
    data/citation_audit.csv       per-edition URL accounting
    data/top_domains.csv          top 25 domains per edition by citation count

Running this step is optional: the three files ship with the package. It is
included so the derivation from raw wikitext is inspectable and repeatable.
"""
import collections, csv, gzip, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib
import estimators as A

# Where step 4 left the fetched wikitext. Override with WIKITEXT_DIR.
WIKITEXT = os.environ.get('WIKITEXT_DIR') or os.path.join(lib.DATA, 'wikitext')
YEARS = [str(y) for y in range(2015, 2026)]
GENERIC = ('com', 'org', 'net', 'info', 'edu', 'gov', 'int', 'io', 'co')

rows = []
audit = collections.defaultdict(collections.Counter)
domains = collections.defaultdict(collections.Counter)


def audit_text(text, wiki, local_tlds):
    """Per-edition URL accounting, mirroring the pipeline the extractor applies.

    Counters are cumulative over stages: a URL whose archive wrapper resolves is
    counted as resolved even if the resolved host is later dropped.
    """
    c = audit[wiki]
    for m in A.URL.finditer(text):
        host, path = m.group(1).lower().strip('.'), m.group(2) or ''
        c['raw'] += 1
        if 'archive.org' in host or 'archive.today' in host or 'archive.ph' in host:
            a = A.ARCH.search(host + path)
            if not a:
                c['archive_unresolved_dropped'] += 1
                continue
            host = a.group(1).lower().strip('.')
            c['archive_resolved'] += 1
        host = host.split('@')[-1]
        while host.startswith(('www.', 'm.', 'www2.', 'en.m.')):
            host = host.split('.', 1)[1]
        if any(host == s_ or host.endswith('.' + s_) for s_ in A.SELF):
            c['self_ref_dropped'] += 1
            continue
        if '.' not in host:
            c['no_dot_dropped'] += 1
            continue
        c['classified'] += 1
        domains[wiki][host] += 1
        tld = host.split('.')[-1]
        if tld in local_tlds:
            c['cctld_local'] += 1
        elif tld in GENERIC:
            c['generic_tld'] += 1
        else:
            c['other_cctld'] += 1


def audit_edition(wiki, tags):
    """Audit every fetched article of an edition, not only the sampled arms."""
    lt = lib.LOCAL[wiki]
    for tag in tags:
        cf = os.path.join(WIKITEXT, 'text2_%s%s.json' % (wiki, tag))
        if not os.path.exists(cf):
            continue
        for _, txt in json.load(open(cf, encoding='utf-8')).items():
            if txt:
                audit_text(txt, wiki, lt)
        

def emit(wiki, tag, kind):
    cf = os.path.join(WIKITEXT, 'text2_%s%s.json' % (wiki, tag))
    pf = os.path.join(lib.SAMPLES, 'cand_%s%s.json' % (wiki, tag))
    if not (os.path.exists(cf) and os.path.exists(pf)):
        return 0
    cand = json.load(open(pf, encoding='utf-8'))
    cache = json.load(open(cf, encoding='utf-8'))
    lt = lib.LOCAL[wiki]
    n = 0
    for c in cand:
        t = c['title'].replace('_', ' ')
        txt = cache.get(t)
        if not txt:
            continue
        h = A.extract_hosts(txt)
        # Two locality rules: the ccTLD rule as first written, and the corrected
        # rule that also excludes multinational platform mirrors. Shipping both
        # lets the sensitivity analysis run without re-reading wikitext.
        cctld = sum(1 for x in h if x.split('.')[-1] in lt)
        loc = sum(1 for x in h if lib.is_local(x, lt))
        rows.append({
            'wiki': wiki, 'sample': kind, 'tag': tag, 'arm': c['arm'],
            'editor': c.get('editor', ''), 'month': c.get('month', ''),
            'exp': c.get('exp', ''),
            'is_list': lib.is_list(t),
            'local': loc, 'local_cctld_only': cctld, 'total': len(h),
            'kb': round(len(txt) / 1000.0, 4),
            'topic_cell': lib.topic_cell(txt),
        })
        n += 1
    return n


if __name__ == '__main__':
    tot = 0
    for w in ('ca', 'he'):
        for y in YEARS:
            k = emit(w, y, 'yearly')
            tot += k
            print('  yearly %s %s: %d' % (w, y, k), flush=True)
    for w in ('ca', 'he', 'tr', 'id'):
        k = emit(w, 'WE2', 'within_editor')
        tot += k
        print('  within-editor %s: %d' % (w, k), flush=True)

    for w in ('ca', 'he', 'tr', 'id'):
        audit_edition(w, ['WE2'] + (YEARS if w in ('ca', 'he') else []))

    cols = ['wiki', 'sample', 'tag', 'arm', 'editor', 'month', 'exp', 'is_list',
            'local', 'local_cctld_only', 'total', 'kb', 'topic_cell']
    with gzip.open(lib.FEATURES, 'wt', newline='', encoding='utf-8', compresslevel=9) as fh:
        w_ = csv.DictWriter(fh, fieldnames=cols)
        w_.writeheader()
        w_.writerows(rows)
    print('wrote data/article_features.csv.gz : %d rows' % tot)

    keys = ['raw', 'self_ref_dropped', 'archive_resolved', 'archive_unresolved_dropped',
            'no_dot_dropped', 'classified', 'cctld_local', 'generic_tld', 'other_cctld']
    with open(os.path.join(lib.DATA, 'citation_audit.csv'), 'w', newline='',
              encoding='utf-8') as fh:
        w_ = csv.writer(fh)
        w_.writerow(['wiki'] + keys)
        for wk in ('ca', 'he', 'tr', 'id'):
            w_.writerow([wk] + [audit[wk][k] for k in keys])
    print('wrote data/citation_audit.csv')

    with open(os.path.join(lib.DATA, 'top_domains.csv'), 'w', newline='',
              encoding='utf-8') as fh:
        w_ = csv.writer(fh)
        w_.writerow(['wiki', 'rank', 'domain', 'citations', 'flagged_local_corrected_rule'])
        for wk in ('ca', 'he', 'tr', 'id'):
            for i, (host, n_) in enumerate(domains[wk].most_common(25), 1):
                w_.writerow([wk, i, host, n_, int(lib.is_local(host, lib.LOCAL[wk]))])
    print('wrote data/top_domains.csv')
