"""Step 8: fetch the text of the fixed-age revisions.

    python step8_fetch_snapshots.py <wiki>

Reads data/snapshots/revisions_<wiki>.csv (step 7) and fetches the text of each
creation revision and each 180-day revision through the public MediaWiki
action API (50 revision identifiers per request, no credentials, a pause
between requests, back-off on HTTP 429). Text is cached under
data/wikitext_snapshots/ (or $WIKITEXT_DIR); the step resumes after an
interruption and a re-run retries any batch that failed. Step 9 turns the
cached text into the per-article host lists the analyses read.
"""
import csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
import lib

UA = 'cross-lingual-content-migration-study/1.0 (academic research; low rate)'
CACHE = os.environ.get('WIKITEXT_DIR') or os.path.join(lib.DATA, 'wikitext_snapshots')
PAUSE = float(os.environ.get('FETCH_PAUSE', 2.0))


def get(url, tries=12):
    """GET with polite pacing; honours Retry-After on HTTP 429/503. None on failure."""
    d = 30.0
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            return json.load(urllib.request.urlopen(req, timeout=180))
        except urllib.error.HTTPError as e:
            wait = e.headers.get('Retry-After') if e.headers else None
            wait = float(wait) if wait and wait.isdigit() else d
            print('  HTTP %d, waiting %.0fs' % (e.code, wait), flush=True)
            time.sleep(wait); d = min(d * 2, 900)
        except Exception as e:
            print('  %s, waiting %.0fs' % (type(e).__name__, d), flush=True)
            time.sleep(d); d = min(d * 2, 900)
    return None


def fetch(wiki, revids):
    os.makedirs(CACHE, exist_ok=True)
    cf = os.path.join(CACHE, 'revtext_%s.json' % wiki)
    cache = json.load(open(cf, encoding='utf-8')) if os.path.exists(cf) else {}
    todo = sorted({r for r in revids if r not in cache}, key=int)
    print('%s: %d revisions, %d cached, %d to fetch' % (wiki, len(set(revids)), len(cache), len(todo)), flush=True)
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        q = {'action': 'query', 'prop': 'revisions', 'rvprop': 'ids|content',
             'rvslots': 'main', 'format': 'json', 'formatversion': '2',
             'revids': '|'.join(chunk)}
        d = get('https://%s.wikipedia.org/w/api.php?' % wiki + urllib.parse.urlencode(q))
        if d is None:
            print('  giving up on this batch for now; rerun to retry', flush=True)
            continue
        for pg in d.get('query', {}).get('pages', []):
            for rv in pg.get('revisions', []):
                try:
                    cache[str(rv['revid'])] = rv['slots']['main']['content']
                except KeyError:
                    cache[str(rv['revid'])] = ''      # content hidden or removed
        for b in d.get('query', {}).get('badrevids', {}) or {}:
            cache[str(b)] = ''                        # revision deleted
        if (i // 50) % 10 == 0:
            json.dump(cache, open(cf, 'w', encoding='utf-8'), ensure_ascii=False)
            print('  %d/%d' % (min(i + 50, len(todo)), len(todo)), flush=True)
        time.sleep(PAUSE)
    json.dump(cache, open(cf, 'w', encoding='utf-8'), ensure_ascii=False)
    return cache


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    w = sys.argv[1]
    revs = list(csv.DictReader(open(os.path.join(lib.DATA, 'snapshots', 'revisions_%s.csv' % w), encoding='utf-8')))
    fetch(w, [r['create_rev'] for r in revs] + [r['age_rev'] for r in revs])
