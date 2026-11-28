"""Step 3: the within-editor sample.

    python step3_sample_within_editor.py <dump.bz2>=<wiki> [...]

Finds editors who created articles both with and without the translation tool
("both-mode" editors), keeps those with at least two creations in each mode, and
draws up to four articles per mode per editor (seed 101). Writes
data/samples/cand_<wiki>WE2.json.

Editors are released as opaque per-edition codes, never account identifiers.
"""
import bz2, sys, json, os, random, collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
from lib import SAMPLES

sys.stdout.reconfigure(encoding='utf-8')
E_ENT, E_TYPE, E_USER, P_TITLE, P_NS, R_PARENT, TAGS, ANON, BOT_H, BOT_C = 2, 3, 6, 30, 33, 61, 77, 19, 14, 15


def creators(path):
    out = collections.defaultdict(lambda: {'cx': [], 'nat': []})
    for line in bz2.open(path, 'rt', encoding='utf-8', errors='replace'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 78 or p[E_ENT] != 'revision':
            continue
        if not (p[E_TYPE] == 'create' and p[P_NS] == '0' and p[R_PARENT] in ('0', '')):
            continue
        if p[ANON] == 'true' or p[BOT_H] not in ('', 'false') or p[BOT_C] not in ('', 'false'):
            continue
        u = p[E_USER]
        if not u:
            continue
        out[u]['cx' if 'contenttranslation' in p[TAGS] else 'nat'].append(p[P_TITLE])
    return out


if __name__ == '__main__':
    store = {}
    for spec in sys.argv[1:]:
        path, wiki = spec.split('=')
        ed = creators(path)
        cx_only = [u for u, v in ed.items() if v['cx'] and not v['nat']]
        nat_only = [u for u, v in ed.items() if v['nat'] and not v['cx']]
        both = [u for u, v in ed.items() if v['cx'] and v['nat']]
        ncx = sum(len(v['cx']) for v in ed.values())
        cxb = sum(len(ed[u]['cx']) for u in both)
        top = sorted(ed.items(), key=lambda kv: -len(kv[1]['cx']))[:10]
        share = sum(len(v['cx']) for _, v in top) / max(ncx, 1)
        print('%s: %d cx-only, %d nat-only, %d both | %.0f%% of CX by both-mode | top-10 translators %.0f%%'
              % (wiki, len(cx_only), len(nat_only), len(both), 100 * cxb / max(ncx, 1), 100 * share))
        store[wiki] = {u: ed[u] for u in both}

    # WE2 draw: session code, seed 101, editors with >=2 in each mode, <=4 per mode
    random.seed(101)
    for wiki, eds in store.items():
        elig = {u: v for u, v in eds.items() if len(v['cx']) >= 2 and len(v['nat']) >= 2}
        # Editors enter the analysis only as a grouping key, so the released
        # sample carries an opaque per-edition code rather than the account id.
        code = {u: 'e%04d' % i for i, u in enumerate(sorted(elig), 1)}
        out = []
        for u, v in elig.items():
            for arm in ('cx', 'nat'):
                for t in random.sample(v[arm], min(4, len(v[arm]))):
                    out.append({'title': t, 'arm': arm, 'editor': code[u],
                                'month': '', 'exp': ''})
        json.dump(out, open(os.path.join(SAMPLES, 'cand_%sWE2.json' % wiki), 'w',
                            encoding='utf-8'), ensure_ascii=False)
        ncx = sum(1 for r in out if r['arm'] == 'cx')
        print('%s WE2: %d paired editors -> %d articles (%d cx / %d nat)'
              % (wiki, len(elig), len(out), ncx, len(out) - ncx))
