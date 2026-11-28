"""Step 2: the yearly cross-sectional sample.

    python step2_sample_yearly.py <dump.bz2>=<wiki> <year> <n_per_arm>

Draws n articles per arm (translated / native) from one edition-year of article
creations, excluding anonymous and bot creations, and records the creation month
and the creator's edit-count band. Seed 13. Writes data/samples/cand_<wiki><year>.json.
"""
import bz2, sys, random, json, os, collections
sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'common'))
from lib import SAMPLES
E_ENT,E_TYPE,E_TS,P_TITLE,P_NS,R_PARENT,TAGS,ANON,BOT_H,BOT_C,REVCOUNT = 2,3,4,30,33,61,77,19,14,15,27
def bucket(n):
    try: n=int(n)
    except: return 'na'
    return '0-99' if n<100 else '100-999' if n<1000 else '1k-10k' if n<10000 else '10k+'
path,wiki = sys.argv[1].split('='); tag=sys.argv[2]; N=int(sys.argv[3])
rows={'cx':[], 'nat':[]}
for line in bz2.open(path,'rt',encoding='utf-8',errors='replace'):
    p=line.rstrip('\n').split('\t')
    if len(p)<78 or p[E_ENT]!='revision': continue
    if not(p[E_TYPE]=='create' and p[P_NS]=='0' and p[R_PARENT] in ('0','')): continue
    if p[ANON]=='true' or p[BOT_H] not in ('','false') or p[BOT_C] not in ('','false'): continue
    t=p[P_TITLE]
    if not t or ':' in t: continue
    rec={'title':t,'month':p[E_TS][:7],'exp':bucket(p[REVCOUNT])}
    rows['cx' if 'contenttranslation' in p[TAGS] else 'nat'].append(rec)
random.seed(13)
out=[]
for arm in ('cx','nat'):
    s=random.sample(rows[arm], min(N,len(rows[arm])))
    for r in s: r['arm']=arm; out.append(r)
json.dump(out, open(os.path.join(SAMPLES, f'cand_{wiki}{tag}.json'), 'w',
                    encoding='utf-8'), ensure_ascii=False)
print(f'{wiki}{tag}: pool cx={len(rows["cx"]):,} nat={len(rows["nat"]):,} -> sampled {len(out):,}')
