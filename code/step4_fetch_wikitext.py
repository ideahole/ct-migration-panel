"""Step 4: fetch the current wikitext of every sampled article.

    python step4_fetch_wikitext.py <wiki> <tag>          e.g. ca 2019 | ca WE2

Reads data/samples/cand_<wiki><tag>.json and writes data/wikitext/text2_<wiki><tag>.json.
Uses only the public MediaWiki action API, no credentials, 25 titles per request
with a pause between batches. Safe to interrupt and rerun: it resumes from
whatever is already cached.
"""
import json, os, sys, time, urllib.request, urllib.parse

sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
from lib import DATA, SAMPLES

WIKITEXT = os.environ.get('WIKITEXT_DIR') or os.path.join(DATA, 'wikitext')
UA = 'cross-lingual-content-migration-study/1.0 (academic research; low rate)'


def get(u, tries=6):
    d = 3.0
    for _ in range(tries):
        try:
            req = urllib.request.Request(u, headers={'User-Agent': UA})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(d); d *= 2; continue
            return None
        except Exception:
            time.sleep(d); d *= 2
    return None


def run(wiki, tag, batch=25):
    os.makedirs(WIKITEXT, exist_ok=True)
    cand = json.load(open(os.path.join(SAMPLES, 'cand_%s%s.json' % (wiki, tag)),
                          encoding='utf-8'))
    titles = sorted({c['title'].replace('_', ' ') for c in cand})
    cf = os.path.join(WIKITEXT, 'text2_%s%s.json' % (wiki, tag))
    cache = json.load(open(cf, encoding='utf-8')) if os.path.exists(cf) else {}
    todo = [t for t in titles if t not in cache]
    print('%s%s: %d titles, %d cached, %d to fetch' % (wiki, tag, len(titles), len(cache), len(todo)), flush=True)
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        q = {'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main',
             'format': 'json', 'formatversion': '2', 'titles': '|'.join(chunk)}
        d = get('https://%s.wikipedia.org/w/api.php?' % wiki + urllib.parse.urlencode(q))
        if d:
            for pg in d.get('query', {}).get('pages', []):
                try:
                    cache[pg['title']] = pg['revisions'][0]['slots']['main']['content']
                except Exception:
                    cache[pg['title']] = ''
        for t in chunk:
            cache.setdefault(t, '')
        if (i // batch) % 20 == 0:
            json.dump(cache, open(cf, 'w', encoding='utf-8'), ensure_ascii=False)
            print('  %d/%d' % (min(i + batch, len(todo)), len(todo)), flush=True)
        time.sleep(1.2)
    json.dump(cache, open(cf, 'w', encoding='utf-8'), ensure_ascii=False)
    got = sum(1 for t in titles if cache.get(t))
    print('done: %d/%d titles have text' % (got, len(titles)))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], sys.argv[2])
