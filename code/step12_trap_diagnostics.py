"""Step 12: apparatus diagnostics behind traps 1, 2 and 7 (2023 dumps).

    python step12_trap_diagnostics.py <dump.bz2>=<wiki> [...]

Writes data/trap_apparatus.csv with, per edition:
  * revisions, mobile_revisions        mainspace revisions and those tagged as
                                       mobile edits (trap 1: interface mix)
  * reverts, tool_reverts              identity reverts and those made with a
                                       semi-automated tool or rollback (trap 2)
data/trap_tags.csv with mainspace revisions by interface (mobile or not) and
editor type (anonymous, bot, registered) and how many carry a community-defined
change tag, i.e. any tag outside the software-defined set below, and
data/trap_tag_inventory.csv with the revisions carrying each such tag (trap 1);
data/trap_reverts.csv with identity reverts by mode (one-click rollback, undo
or a revert tool, versus manual) and how many carry a free-text summary that is
written by hand: a manual revert with a non-empty summary; reverts made by
rollback, undo or a tool carry a software-generated summary and count as not
free-text (trap 2); and data/trap_deletion.csv with, per
edition, creator-experience band, creation-size band and arm, the human content
creations of 2023 and how many were later deleted (a diagnostic reported in the
text, not a trap).
"""
import bz2, collections, csv, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

E_ENTITY, E_TYPE, P_NS, R_PARENT, TAGS = 2, 3, 33, 61, 77
ANON, BOT_H, BOT_C, REVCOUNT, R_BYTES, R_DELETED, R_ISREVERT = 19, 14, 15, 27, 65, 70, 75
TOOL_TAGS = ('mw-rollback', 'twinkle', 'adiutor', 'huggle', 'redwarn', 'ultraviolet', 'swviewer', 'stki')
COMMENT = 5
# Tags defined by MediaWiki software or extensions, editing interfaces and tools;
# every other tag is defined by the community (edit filters, local tags).
SOFTWARE = ('mw-', 'visualeditor', 'mobile', 'wikieditor', 'oauth cid', 'contenttranslation', 'disambiguator',
            'newcomer task', 'editcheck', 'android app', 'ios app', 'app-', 'advanced mobile', 'discussiontools',
            'campaign-', 'sectiontranslation', 'convenient-discussions', 'awb', 'huggle', 'twinkle', 'adiutor',
            'redwarn', 'ultraviolet', 'swviewer', 'stki', 'rollback', 'massmessage', 'centralnotice', 'cat-a-lot',
            'hotcat', 'wikidata', 'suggested', 'image', 'section-', 'paste', 'pywikibot', 'quickcategories',
            'citoid', 'reference-', 'ipinfo', 'emoji', 'cx-', 'popups', 'nuke', 'replaced')
UNDO = ('mw-undo', 'mw-rollback') + TOOL_TAGS


def software(t):
    return t.startswith(SOFTWARE)


def band(n):
    try:
        n = int(n)
    except ValueError:
        return 'na'
    return '0-99' if n < 100 else '100-999' if n < 1000 else '1k-10k' if n < 10000 else '10k+'


if __name__ == '__main__':
    app, dele = [], collections.Counter()
    tags_rows, rev_rows, inv_rows = [], [], []
    for spec in sys.argv[1:]:
        path, w = spec.rsplit('=', 1)
        c = collections.Counter()
        tg, rv, inv = collections.Counter(), collections.Counter(), collections.Counter()
        for line in bz2.open(path, 'rt', encoding='utf-8', errors='replace'):
            p = line.rstrip('\n').split('\t')
            if len(p) < 78 or p[E_ENTITY] != 'revision' or p[P_NS] != '0':
                continue
            tags = p[TAGS].lower()
            tl = [t.strip() for t in tags.strip('{}').split(',') if t.strip()]
            c['revisions'] += 1
            who = 'anonymous' if p[ANON] == 'true' else 'bot' if (p[BOT_H] not in ('', 'false', '[]') or
                                                                  p[BOT_C] not in ('', 'false', '[]')) else 'registered'
            ui = 'mobile' if 'mobile edit' in tl else 'desktop'
            tg[(ui, who, 'n')] += 1
            tg[(ui, who, 'tagged')] += any(not software(t) for t in tl)
            for t in set(tl):
                if not software(t):
                    inv[t] += 1
            if 'mobile edit' in tags:
                c['mobile_revisions'] += 1
            if p[R_ISREVERT] == 'true':
                c['reverts'] += 1
                if any(t in tags for t in TOOL_TAGS):
                    c['tool_reverts'] += 1
                mode = 'tool' if any(t in tl for t in UNDO) or any(t in tags for t in TOOL_TAGS) else 'manual'
                rv[(mode, 'n')] += 1
                rv[(mode, 'free')] += mode == 'manual' and bool(p[COMMENT].strip())
            if (p[E_TYPE] == 'create' and p[R_PARENT] in ('0', '') and p[ANON] != 'true'
                    and p[BOT_H] in ('', 'false') and p[BOT_C] in ('', 'false')
                    and int(p[R_BYTES] or 0) > 100):
                arm = 'cx' if 'contenttranslation' in tags else 'nat'
                nb = int(p[R_BYTES] or 0)
                size = '<1k' if nb < 1000 else '1-3k' if nb < 3000 else '3-10k' if nb < 10000 else '10k+'
                k = (w, band(p[REVCOUNT]), size, arm)
                dele[k + ('n',)] += 1
                dele[k + ('deleted',)] += p[R_DELETED] == 'true'
        app.append([w, c['revisions'], c['mobile_revisions'], c['reverts'], c['tool_reverts']])
        for (ui, who, k), v in tg.items():
            if k == 'n':
                tags_rows.append([w, ui, who, v, tg[(ui, who, 'tagged')]])
        inv_rows.extend([w, t, n] for t, n in inv.most_common())
        for (mode, k), v in rv.items():
            if k == 'n':
                rev_rows.append([w, mode, v, rv[(mode, 'free')]])
        print('scanned', w, dict(c), flush=True)
    with open(os.path.join(lib.DATA, 'trap_apparatus.csv'), 'w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh)
        wr.writerow(['wiki', 'revisions', 'mobile_revisions', 'reverts', 'tool_reverts'])
        wr.writerows(app)
    with open(os.path.join(lib.DATA, 'trap_tags.csv'), 'w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh)
        wr.writerow(['wiki', 'interface', 'editor', 'revisions', 'community_tagged'])
        wr.writerows(sorted(tags_rows))
    with open(os.path.join(lib.DATA, 'trap_tag_inventory.csv'), 'w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh)
        wr.writerow(['wiki', 'tag', 'revisions'])
        wr.writerows(inv_rows)
    with open(os.path.join(lib.DATA, 'trap_reverts.csv'), 'w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh)
        wr.writerow(['wiki', 'mode', 'reverts', 'free_text_summary'])
        wr.writerows(sorted(rev_rows))
    keys = sorted({k[:4] for k in dele})
    with open(os.path.join(lib.DATA, 'trap_deletion.csv'), 'w', newline='', encoding='utf-8') as fh:
        wr = csv.writer(fh)
        wr.writerow(['wiki', 'experience', 'creation_size', 'arm', 'creations', 'deleted'])
        for k in keys:
            wr.writerow(list(k) + [dele[k + ('n',)], dele[k + ('deleted',)]])
    print('wrote data/trap_apparatus.csv and data/trap_deletion.csv')
