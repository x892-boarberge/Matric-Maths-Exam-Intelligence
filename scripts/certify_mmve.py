"""Read-only evidence gate. Never promotes content or writes to pools."""
import argparse,csv,hashlib,json,re
from collections import Counter,defaultdict
from pathlib import Path
CRITERIA=('answer','worked_solution','alternatives','memo_alignment','marks','difficulty','constraints','distinctness','linked_consistency','diagnosis','intervention','traceability')
def digest(raw): return hashlib.sha256(raw).hexdigest()
def record_hash(r): return digest(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
def marks_check(r,official):
    groups=defaultdict(int); indices=set()
    for s in r.get('step_scheme',[]):
        g=s.get('method_group'); i=s.get('index'); m=s.get('marks')
        if not g or type(i) is not int or type(m) is not int or m<=0 or (g,i) in indices: return 'FAIL'
        indices.add((g,i)); groups[g]+=m
    if not groups or not official: return 'REVIEW'
    return 'PASS' if set(groups.values())==set(official.values()) and len(set(official.values()))==1 else 'FAIL'
def decision(r,raw_hash,answer,official,duplicate):
    c=dict.fromkeys(CRITERIA,'REVIEW')
    c['marks']=marks_check(r,official)
    c['distinctness']='FAIL' if duplicate else 'REVIEW' # exact uniqueness is not mathematical diversity
    # Legacy answer check is evidence, not independent certification.
    if answer and answer.get('pool_sha256')==raw_hash and answer.get('question')==r.get('variant_question') and answer.get('original_answer')==r.get('expected_answer',r.get('expected')):
        if answer.get('status')=='FAIL': c['answer']='FAIL'
        observed=answer.get('status')
    else: observed='UNBOUND'
    return dict(criteria=c,legacy_answer_check=observed,record_sha256=record_hash(r),pool_sha256=raw_hash,certification='BLOCKED' if 'FAIL' in c.values() else 'REVIEW')
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('pools',type=Path); ap.add_argument('memo',type=Path); ap.add_argument('results',type=Path); a=ap.parse_args()
    official=defaultdict(lambda:defaultdict(int))
    with a.memo.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f): official[r['question_id']][r['method_group']]+=int(r['marks'])
    answers={}
    for line in a.results.read_text(encoding='utf-8-sig').splitlines():
        r=json.loads(line)
        if 'index' in r: answers[(r['pool_sha256'],r['index'])]=r
    counts=Counter(); checks=Counter(); families=0
    for p in sorted(a.pools.glob('2025_P1_Q*_pool.json')):
        m=re.fullmatch(r'2025_P1_Q([123]\..+)_pool\.json',p.name)
        if not m: continue
        raw=p.read_bytes(); h=digest(raw); rows=json.loads(raw)['variants']; families+=1
        qs=Counter(' '.join(r['variant_question'].split()) for r in rows)
        for i,r in enumerate(rows):
            out=decision(r,h,answers.get((h,i)),official.get('2025_P1_Q'+m[1]),qs[' '.join(r['variant_question'].split())]>1)
            counts[out['certification']]+=1; checks[out['legacy_answer_check']]+=1
            print(json.dumps(dict(pool=p.name,index=i,id=r.get('variant_id'),**out)))
    print(json.dumps(dict(families=families,records=sum(counts.values()),certification=dict(counts),legacy_answer_checks=dict(checks),fully_certified=0)))
    return 0 if families==15 else 2
if __name__=='__main__': raise SystemExit(main())
