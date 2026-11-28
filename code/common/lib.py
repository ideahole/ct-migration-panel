"""Shared definitions: paths, the locality rule, the topic classifier, and the
loader for the derived per-article feature table.

All paths are resolved relative to this file, so the package runs from anywhere.
"""
import csv, gzip, io, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, 'data')
RESULTS = os.path.join(ROOT, 'results')
SAMPLES = os.path.join(DATA, 'samples')
FEATURES = os.path.join(DATA, 'article_features.csv.gz')
PANEL = os.path.join(DATA, 'migration_panel.csv')
SOURCES = os.path.join(DATA, 'migration_sources.csv')

# ----------------------------------------------------------------- rules
# Country-code TLD per edition. Precision-oriented: local outlets on generic
# TLDs are missed, so local shares are conservative lower bounds.
LOCAL = {'ca': {'cat'}, 'he': {'il'}, 'tr': {'tr'}, 'id': {'id'}, 'vi': {'vn'}}

# Multinational platform hosts that appear under local ccTLDs (e.g. a Google
# Books mirror on a national domain) are not local authority. Excluding them is
# the audit-driven correction described in the paper.
PLATFORM_MIRRORS = ('google.',)

# List/index pages are excluded: a handful of them cite a single database
# hundreds of times and would dominate any pooled ratio.
LIST_PREFIXES = ('llista de', 'llista d', 'annex', 'list of', 'daftar', 'liste ', 'רשימת')
LIST_SUFFIXES = (' listesi',)          # Turkish list titles end in "listesi"


def is_list(title):
    """List pages (Catalan, Hebrew, Indonesian and English prefixes; Turkish suffix)."""
    t = title.replace('_', ' ').lower()
    return int(t.startswith(LIST_PREFIXES) or t.endswith(LIST_SUFFIXES))

# Category prefixes across the studied editions. A single-language pattern here
# silently defaults on the other editions, which is one of the documented traps.
CATEGORY_RE = re.compile(
    r'\[\[\s*(?:Categoria|Category|Categoría|Catégorie|Kategori|Kateqoriya|'
    r'קטגוריה|Thể loại)\s*:\s*([^\]|]+)', re.I)

CAP = 20   # per-article citation cap
REDIRECT_BYTES = 100   # a creation revision this small is a redirect, not an article


def capped(local, total):
    """Proportional cap: an article contributes at most CAP citations, and its
    local citations are scaled by the same factor, so capping never changes an
    article's own local share."""
    if total <= CAP:
        return float(local), float(total)
    f = CAP / total
    return local * f, float(CAP)


def is_local(host, local_tlds):
    if host.split('.')[-1] not in local_tlds:
        return False
    return not any(pm in host for pm in PLATFORM_MIRRORS)


def topic_cell(text):
    """First non-year category, used as the topic stratum."""
    for c in CATEGORY_RE.findall(text):
        c = c.strip().lower()
        if not re.search(r'\d', c) and len(c) > 2:
            return 'cat:' + c[:40]
    return 'none'


def write_result(name, lines):
    os.makedirs(RESULTS, exist_ok=True)
    p = os.path.join(RESULTS, name)
    with open(p, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('\n[written] results/%s' % name)
