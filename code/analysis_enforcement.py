"""Enforcement rates stratified by editor type.

Regenerates the revert-rate figures of Section 6: rates by editor stratum, the composition
of revisions across strata, and the raw versus composition-standardized overall
rates. Standardization reweights every edition to the pooled stratum mix, which
is what shrinks the apparent cross-edition spread.

Input: data/enforcement_strata.csv (written by step6_scan_enforcement.py).
"""
import collections, csv, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

WIKIS = ('ca', 'he', 'tr', 'id')
BUCKETS = ['anon', 'reg:0-99', 'reg:100-999', 'reg:1k-10k', 'reg:10k+', 'bot']
LABEL = {'anon': 'anonymous', 'reg:0-99': 'registered, <100 edits',
         'reg:100-999': 'registered, 100-999', 'reg:1k-10k': 'registered, 1k-10k',
         'reg:10k+': 'registered, 10k+', 'bot': 'bot'}
out = []


def p(s=''):
    print(s)
    out.append(s)


def row(label, vals):
    p('%-30s' % label + ''.join('%8s' % v for v in vals))


C = collections.defaultdict(lambda: [0, 0])
for r in csv.DictReader(open(os.path.join(lib.DATA, 'enforcement_strata.csv'),
                             encoding='utf-8')):
    C[(r['wiki'], r['stratum'])] = [int(r['revisions']), int(r['reverted'])]

tot = {w: sum(C[(w, b)][0] for b in BUCKETS) for w in WIKIS}
grand = sum(tot.values())
mix = {b: sum(C[(w, b)][0] for w in WIKIS) / grand for b in BUCKETS}

p('=' * 78)
p('Section 6  Revert rate by editor stratum (tooling null applied to enforcement)')
p('=' * 78)
p('%-30s' % 'Revert rate (%)' + ''.join('%8s' % w for w in WIKIS))
p('-' * 78)
for b in BUCKETS:
    row(LABEL[b], ['%.1f' % (100 * C[(w, b)][1] / C[(w, b)][0]) if C[(w, b)][0] else '--'
                   for w in WIKIS])
p('-' * 78)
row('bot share of revisions (%)', ['%.1f' % (100 * C[(w, 'bot')][0] / tot[w]) for w in WIKIS])
row('anonymous share (%)', ['%.1f' % (100 * C[(w, 'anon')][0] / tot[w]) for w in WIKIS])
p('-' * 78)
raw = {w: 100 * sum(C[(w, b)][1] for b in BUCKETS) / tot[w] for w in WIKIS}
std = {w: 100 * sum(mix[b] * C[(w, b)][1] / C[(w, b)][0]
                    for b in BUCKETS if C[(w, b)][0]) for w in WIKIS}
row('raw overall', ['%.1f' % raw[w] for w in WIKIS])
row('standardized (pooled mix)', ['%.1f' % std[w] for w in WIKIS])
p('-' * 78)
p('cross-edition spread: raw %.1fx  ->  standardized %.1fx'
  % (max(raw.values()) / min(raw.values()), max(std.values()) / min(std.values())))
p('')
p('mainspace revisions scanned: ' + ', '.join('%s %s' % (w, format(tot[w], ',')) for w in WIKIS))
p('')
p('Ordering check (which edition is lowest / highest within each stratum):')
REG = [b for b in BUCKETS if b.startswith('reg:')]
for b in REG:
    order = sorted(WIKIS, key=lambda w: C[(w, b)][1] / C[(w, b)][0])
    p('  %-22s %s' % (LABEL[b], ' < '.join(order)))
p('  %-22s %s' % ('standardized', ' < '.join(sorted(WIKIS, key=lambda w: std[w]))))
lowest = {sorted(WIKIS, key=lambda w: C[(w, b)][1] / C[(w, b)][0])[0] for b in REG}
p('  lowest edition is the same in every registered stratum: %s'
  % ('yes (%s)' % lowest.pop() if len(lowest) == 1 else 'no'))
p('  full ordering identical across registered strata: %s'
  % ('yes' if len({tuple(sorted(WIKIS, key=lambda w: C[(w, b)][1] / C[(w, b)][0]))
                   for b in REG}) == 1 else 'no'))
p('')
p('pooled stratum mix: ' + ', '.join('%s %.3f' % (b, mix[b]) for b in BUCKETS))

lib.write_result('section6_revert_rates.txt', out)
