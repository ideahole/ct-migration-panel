"""RQ1: panel coverage, volume, and source direction.

Regenerates: Table 2 (coverage), the denominator-inflation figure and the
heavy-machine-translation tag share in Section 3, and the numbers behind
Figure 1 (Content-Translation share over time) and Figure 2 (source composition).
"""
import collections, csv, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

NAMES = {'ca': 'Catalan', 'he': 'Hebrew', 'tr': 'Turkish',
         'id': 'Indonesian', 'vi': 'Vietnamese'}
out = []


def p(s=''):
    print(s)
    out.append(s)


panel = list(csv.DictReader(open(lib.PANEL, encoding='utf-8')))
src = list(csv.DictReader(open(lib.SOURCES, encoding='utf-8')))

# ---------------------------------------------------------------- Table 2
ed = collections.defaultdict(lambda: [0, 0])
yrs = collections.defaultdict(set)
tot_rev = tot_rvd = 0
for r in panel:
    w = r['wiki']
    ed[w][0] += int(r['new_articles'])
    ed[w][1] += int(r['translated_articles'])
    yrs[w].add(r['year_month'][:4])
    tot_rev += int(r['revisions'])
    tot_rvd += int(r['reverted_revisions'])

p('=' * 72)
p('TABLE 2  Panel coverage')
p('=' * 72)
p('%-14s %-8s %12s %12s %8s' % ('Edition', 'Years', 'New', 'CT-assisted', 'Share'))
TN = TT = 0
for w in ('ca', 'he', 'tr', 'id', 'vi'):
    n, t = ed[w]
    TN += n; TT += t
    p('%-14s %-8d %12s %12s %7.1f%%' % (NAMES[w], len(yrs[w]), format(n, ','),
                                        format(t, ','), 100 * t / n))
p('%-14s %-8d %12s %12s %7.1f%%' % ('Total', sum(len(v) for v in yrs.values()),
                                    format(TN, ','), format(TT, ','), 100 * TT / TN))
p('wiki-months: %d   editions: %d' % (len(panel), len(ed)))
pages = collections.Counter()
for r in panel:
    pages[r['wiki']] += int(r['new_pages'])
p('redirect share of page creations (creation revision <= %d bytes): %s'
  % (lib.REDIRECT_BYTES, ', '.join('%s %.1f%%' % (w, 100 * (1 - ed[w][0] / pages[w])) for w in ('ca', 'he', 'tr', 'id', 'vi'))))
p('all page creations %s; content creations %s' % (format(sum(pages.values()), ','), format(TN, ',')))

# --------------------------------------------- Section 3: denominator inflation
p('')
p('Denominator inflation if revision_parent_id=0 is omitted:')
NP = sum(pages.values())
p('  mainspace revisions %s / page creations %s = %.1fx'
  % (format(tot_rev, ','), format(NP, ','), tot_rev / NP))

# -------------------------------------- Section 3: heavy-machine-translation tag
cnt = list(csv.DictReader(open(os.path.join(lib.DATA, 'scan_counters.csv'),
                               encoding='utf-8')))
if cnt:
    p('')
    p('Share of CT creations carrying the high-unmodified-MT tag:')
    for w in ('ca', 'he'):
        cx = sum(int(r['n_cx']) for r in cnt if r['wiki'] == w and r['src_lang'] == '_ALL_')
        mt = sum(int(r['n_cx_heavy_mt']) for r in cnt
                 if r['wiki'] == w and r['src_lang'] != '_ALL_')
        p('  %-11s %s of %s CT creations = %.1f%%'
          % (NAMES[w], format(mt, ','), format(cx, ','), 100 * mt / cx))
    p('  (a lower bound on machine-translation involvement: lightly edited')
    p('   machine output is not flagged)')

# ------------------------------------------------------- Figure 1 underlying
p('')
p('=' * 72)
p('FIGURE 1a  Content-Translation share of new-article creation (percent)')
p('=' * 72)
ann = collections.defaultdict(lambda: [0, 0])
for r in panel:
    k = (r['wiki'], r['year_month'][:4])
    ann[k][0] += int(r['new_articles'])
    ann[k][1] += int(r['translated_articles'])
for w in ('ca', 'he', 'tr', 'id', 'vi'):
    ys = sorted(y for (ww, y) in ann if ww == w)
    p('  %-11s %s' % (NAMES[w], '  '.join('%s:%.1f' % (y, 100 * ann[(w, y)][1] / ann[(w, y)][0])
                                          for y in ys)))

# ------------------------------------------------------- Figure 2 underlying
p('')
p('=' * 72)
p('FIGURE 1b-c  Source composition of Content-Translation inflow (percent)')
p('=' * 72)
comp = collections.defaultdict(collections.Counter)
for r in src:
    if r['source_lang'] != '_UNKNOWN_':
        comp[(r['wiki'], r['year_month'][:4])][r['source_lang']] += int(r['translated_articles'])
mins, maxs = {}, {}
for w in ('ca', 'he', 'tr', 'id', 'vi'):
    ys = sorted(y for (ww, y) in comp if ww == w)
    shares = []
    for y in ys:
        c = comp[(w, y)]
        n = sum(c.values())
        shares.append((y, 100 * c.get('en', 0) / n, 100 * c.get('es', 0) / n))
    p('  %-11s English: %s' % (NAMES[w], '  '.join('%s:%.1f' % (y, e) for y, e, _ in shares)))
    if w == 'ca':
        p('  %-11s Spanish: %s' % ('', '  '.join('%s:%.1f' % (y, s) for y, _, s in shares)))
    if w != 'ca':
        mins[w] = min(e for _, e, _ in shares)
        maxs[w] = max(e for _, e, _ in shares)
p('')
p('  English share outside Catalan spans %.1f%% to %.1f%% across all observed years'
  % (min(mins.values()), max(maxs.values())))

lib.write_result('table2_and_rq1.txt', out)
