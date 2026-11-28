"""Measurement validation audits.

Regenerates the citation-pipeline accounting quoted in Section 4.1 (on the
first-round text samples) and the top-25 audit that led to the corrected
locality rule: the mass-weighted precision the uncorrected ccTLD rule would have
had. The top-100 audit is analysis_locality_audit.py; the topic-classifier
coverage block is printed by analysis_rq2_authority.py.
"""
import collections, csv, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

WIKIS = ('ca', 'he', 'tr', 'id')
out = []


def p(s=''):
    print(s)
    out.append(s)


def row(label, vals, fmt='%8s'):
    p('%-38s' % label + ''.join(fmt % v for v in vals))


aud = {r['wiki']: {k: int(v) for k, v in r.items() if k != 'wiki'}
       for r in csv.DictReader(open(os.path.join(lib.DATA, 'citation_audit.csv'),
                                    encoding='utf-8'))}
tops = collections.defaultdict(list)
for r in csv.DictReader(open(os.path.join(lib.DATA, 'top_domains.csv'), encoding='utf-8')):
    tops[r['wiki']].append((r['domain'], int(r['citations']),
                            int(r['flagged_local_corrected_rule'])))
labels = {(r['wiki'], r['domain']): int(r['local_authority'])
          for r in csv.DictReader(open(os.path.join(lib.DATA, 'domain_labels.csv'),
                                       encoding='utf-8'))}

p('=' * 78)
p('Section 4.1  Citation-pipeline accounting and the top-25 audit')
p('=' * 78)
p('%-38s' % '' + ''.join('%8s' % w for w in WIKIS))
p('-' * 78)

raw = {w: aud[w]['raw'] for w in WIKIS}
row('self-references dropped (%)',
    ['%.1f' % (100 * aud[w]['self_ref_dropped'] / raw[w]) for w in WIKIS])
row('archive wrappers resolved (%)',
    ['%.1f' % (100 * aud[w]['archive_resolved'] / raw[w]) for w in WIKIS])
row('unresolvable wrappers dropped (%)',
    ['%.1f' % (100 * aud[w]['archive_unresolved_dropped'] / raw[w]) for w in WIKIS])
row('classified citations (%)',
    ['%.1f' % (100 * aud[w]['classified'] / raw[w]) for w in WIKIS])
row('generic-TLD share (%)',
    ['%.1f' % (100 * aud[w]['generic_tld'] / raw[w]) for w in WIKIS])

prec, rec, prec_un = [], [], []
for w in WIKIS:
    flagged = sum(n for d, n, f in tops[w] if f)
    flagged_true = sum(n for d, n, f in tops[w] if f and labels.get((w, d), 0))
    # The rule as first written flagged every local ccTLD, mirrors included.
    uncorr = sum(n for d, n, f in tops[w] if d.split('.')[-1] in lib.LOCAL[w])
    uncorr_true = sum(n for d, n, f in tops[w]
                      if d.split('.')[-1] in lib.LOCAL[w] and labels.get((w, d), 0))
    true_mass = sum(n for d, n, f in tops[w] if labels.get((w, d), 0))
    prec.append('%.2f' % (flagged_true / flagged) if flagged else 'n/a')
    prec_un.append('%.2f' % (uncorr_true / uncorr) if uncorr else 'n/a')
    rec.append('%.2f' % (flagged_true / true_mass) if true_mass else 'n/a')
row('locality precision (labelled mass)', prec)
row('locality recall (labelled mass)', rec)

p('')
p('Why the locality rule was corrected: under the uncorrected ccTLD rule,')
p('which counts platform mirrors on local domains as local authority,')
p('mass-weighted precision would have been ' +
  ', '.join('%s %s' % (w, v) for w, v in zip(WIKIS, prec_un)) + '.')
p('Top-25 domains cover %s of classified citation mass per edition.'
  % ', '.join('%s %.0f%%' % (w, 100 * sum(n for _, n, _ in tops[w]) / aud[w]['classified'])
              for w in WIKIS))

lib.write_result('section4_pipeline_audit.txt', out)
