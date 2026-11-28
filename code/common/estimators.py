"""The tested citation extractor and the within-cell estimator.

Two nominally identical filters written at different points in this project
returned different sample sizes and different effects. Everything the analyses
depend on is therefore defined once, here, and covered by a self-test that runs
before any real number is produced:

    python estimators.py

The self-test builds data whose true within-cell contrast is exactly -0.100
under the confounding structure actually present in this setting (translated
articles concentrated in high-baseline cells) and checks that the within-cell
estimator recovers it while a naive difference of means reverses its sign.
"""
import collections, random, re, sys

sys.stdout.reconfigure(encoding='utf-8')

# ---------------------------------------------------------------- extraction
URL = re.compile(r'https?://([^/\s\]|}<>"\']+)(/[^\s\]|}<>"\']*)?')
ARCH = re.compile(r'(?:web\.)?archive\.org/(?:web/)?[^/]*?/(?:https?://)?([^/\s\]|}<>"\']+)')
SELF = ('wikipedia.org', 'wikimedia.org', 'wikidata.org', 'wikisource.org',
        'wiktionary.org')


# Hebrew Wikipedia cites many Israeli publishers through templates that take an
# article identifier instead of a URL ({{ynet|...}}, {{הארץ|...}}); each such
# template is one citation of the publisher's host. Historical newspapers
# ({{דבר|...}} and similar) are cited through the National Library's archive.
TEMPLATE_HOSTS = {'he': {
    'ynet': 'ynet.co.il', 'הארץ': 'haaretz.co.il', 'הארץ1': 'haaretz.co.il', 'themarker': 'themarker.com',
    'גלובס': 'globes.co.il', 'מעריב': 'maariv.co.il', 'וואלה!': 'walla.co.il', 'וואלה': 'walla.co.il',
    'nrg': 'nrg.co.il', 'כלכליסט': 'calcalist.co.il', 'mako': 'mako.co.il', 'מאקו': 'mako.co.il',
    'ישראל היום': 'israelhayom.co.il', 'ערוץ7': 'inn.co.il', 'בשבע': 'inn.co.il', 'הידען': 'hayadan.org.il',
    'one': 'one.co.il', 'ספורט 5': 'sport5.co.il', 'חדשות 13': '13tv.co.il', 'כאן': 'kan.org.il',
    'מקור ראשון': 'makorrishon.co.il', 'סרוגים': 'srugim.co.il', 'jdn': 'jdn.co.il', 'כיפה': 'kipa.co.il',
    'דבר': 'nli.org.il', 'הצופה': 'nli.org.il', 'על המשמר': 'nli.org.il', 'חרות': 'nli.org.il',
    'הבוקר': 'nli.org.il', 'הצפה': 'nli.org.il', 'קול העם': 'nli.org.il'}}
TPL = re.compile(r'\{\{\s*([^|}\n]{1,25}?)\s*\|([^{}]*)\}\}')


def extract_hosts(text, wiki=None):
    """External citation hosts, in order; archive wrappers resolved; self-references dropped.

    Mobile and www prefixes are stripped so that the same outlet is one host.
    An archive wrapper whose target cannot be recovered is dropped rather than
    counted under the archive's own domain, and an archive copy of a URL that
    also appears live is not counted twice. For Hebrew, URL-less publisher
    templates (TEMPLATE_HOSTS) count as citations of the publisher's host.
    """
    pos = []
    for m in TPL.finditer(text) if wiki in TEMPLATE_HOSTS else ():
        h = TEMPLATE_HOSTS[wiki].get(m.group(1).strip().lower())
        if h and 'http' not in m.group(2):
            pos.append((m.start(), h))
    hosts = _url_hosts(text)
    pos.extend(hosts)
    return [h for _, h in sorted(pos, key=lambda x: x[0])]


def _url_hosts(text):
    """(position, host) for every external URL, as described in extract_hosts."""
    def key(host, path):
        host = host.lower().strip('.').split('@')[-1]
        while host.startswith(('www.', 'm.', 'www2.', 'en.m.')):
            host = host.split('.', 1)[1]
        return host + (path or '').rstrip('/')

    matches = list(URL.finditer(text))
    is_arch = lambda h: 'archive.org' in h or 'archive.today' in h or 'archive.ph' in h
    # live URLs present in the article: an archive copy of one of them is the same
    # citation (cite templates carry both url= and archive-url=), not a second one
    live = {key(m.group(1), m.group(2)) for m in matches if not is_arch(m.group(1).lower())}
    out = []
    for m in matches:
        h = m.group(1).lower().strip('.')
        path = m.group(2) or ''
        if is_arch(h):
            a = ARCH.search(h + path)
            if not a:
                continue
            tgt = (h + path)[a.start(1):]
            tp = tgt.split('/', 1)
            if key(tp[0], '/' + tp[1] if len(tp) > 1 else '') in live:
                continue
            h = a.group(1).lower().strip('.')
        h = h.split('@')[-1]
        while h.startswith(('www.', 'm.', 'www2.', 'en.m.')):
            h = h.split('.', 1)[1]
        if any(h == s or h.endswith('.' + s) for s in SELF):
            continue
        if '.' not in h:
            continue
        out.append((m.start(), h))
    return out


# ----------------------------------------------------------------- estimator
def fe_effect(rows):
    """rows: (y, treated, cell). Within-cell demeaning, then OLS slope.

    Only cells containing both arms contribute; cells with one arm are dropped
    rather than silently pulled toward the grand mean.
    """
    by = collections.defaultdict(list)
    for y, cx, cell in rows:
        by[cell].append((y, cx))
    num = den = 0.0
    for _, v in by.items():
        if len(v) < 2:
            continue
        my = sum(a for a, _ in v) / len(v)
        mx = sum(b for _, b in v) / len(v)
        if all(b == mx for _, b in v):
            continue
        for a, b in v:
            num += (b - mx) * (a - my)
            den += (b - mx) ** 2
    return num / den if den else float('nan')


def cluster_boot(rows, n=2000, seed=5):
    """Cluster bootstrap over cells. Returns (lo, hi, two-sided p)."""
    cells = collections.defaultdict(list)
    for r in rows:
        cells[r[2]].append(r)
    keys = list(cells)
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        samp = []
        for _ in keys:
            samp.extend(cells[keys[rnd.randrange(len(keys))]])
        b = fe_effect(samp)
        if b == b:
            out.append(b)
    out.sort()
    if not out:
        return (0, 0, 1.0)
    lo = out[int(.025 * len(out))]
    hi = out[int(.975 * len(out))]
    p = 2 * min(sum(1 for x in out if x <= 0), sum(1 for x in out if x >= 0)) / len(out)
    return lo, hi, p


# --------------------------------------------------------------- self-tests
def selftest():
    t = ('ref https://www.example.cat/a http://bbc.co.uk/b '
         'https://web.archive.org/web/20200101/https://elpais.es/c '
         'https://ca.wikipedia.org/wiki/X')
    h = extract_hosts(t)
    assert 'example.cat' in h, ('www prefix not stripped', h)
    assert 'bbc.co.uk' in h, h
    assert 'elpais.es' in h, ('archive wrapper not resolved', h)
    assert not any('wikipedia' in x for x in h), ('self-reference not dropped', h)
    assert len(h) == 3, h

    # True within-cell effect is exactly -0.100, cell baselines differ widely,
    # and the treated arm is concentrated in the highest-baseline cell.
    rows = []
    for ci, base in enumerate([0.05, 0.50, 0.90]):
        nc = 40 if ci == 2 else 10
        for _ in range(nc):
            rows.append((base - 0.10, 1, 'c%d' % ci))
        for _ in range(25):
            rows.append((base, 0, 'c%d' % ci))
    b = fe_effect(rows)
    assert abs(b - (-0.10)) < 1e-9, ('within-cell estimator wrong', b)
    naive = (sum(y for y, c, _ in rows if c == 1) / sum(1 for _, c, _ in rows if c == 1)
             - sum(y for y, c, _ in rows if c == 0) / sum(1 for _, c, _ in rows if c == 0))
    assert naive > 0, ('naive difference should reverse sign here', naive)

    # The synthetic cells carry no noise, so every resample returns the same
    # coefficient and the interval collapses onto the truth up to rounding.
    lo, hi, _ = cluster_boot(rows, n=200)
    assert lo - 1e-9 <= -0.10 <= hi + 1e-9, ('bootstrap misses the truth', lo, hi)

    print('selftest OK  (within-cell estimator recovers -0.100; '
          'naive difference gives %+.3f)' % naive)


if __name__ == '__main__':
    selftest()
