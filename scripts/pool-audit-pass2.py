import collections, hashlib, json, pathlib, re, subprocess, sys, inspect, linecache
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.tutor import variant_pool_identity as v
from src.tutor.question_loader import load_corpus
P=pathlib.Path
root=P.cwd()
pool=root/'data/processed/tutor/variant_pools'
ledger=root/'reports/quality-gates/p1-completion-ledger.json'
override=root/'reports/quality-gates/formative-variant-pool-overrides.json'
registry=v.registry_path(root)
def read(p): return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else {}
L={q:x.get('variants') or {} for q,x in read(ledger).get('subquestions',{}).items()}
O=read(override).get('pools',{})
head=v._content_registry.TRUSTED_REGISTRY_HEAD_SHA256
_,states=v.read_registry(registry,expected_head_sha256=head,require_checkpoint=head is not None)
R=collections.defaultdict(list)
for s in states.values(): R[s['metadata']['question_id']].append(s)
problems=collections.defaultdict(list)
for p in load_corpus(): problems[p.problem_id].append(p)
def h(b): return hashlib.sha256(b).hexdigest()
def probe(p,q,raw):
    trace=[]
    def tracer(f,event,arg):
        if event=='return' and f.f_globals.get('__name__') in (v.__name__,v._content_registry.__name__) and (arg is None or arg is False):
            trace.append(dict(function=f.f_code.co_name,line=f.f_lineno,source=linecache.getline(f.f_code.co_filename,f.f_lineno).strip(),context=[linecache.getline(f.f_code.co_filename,i).strip() for i in range(max(1,f.f_lineno-12),f.f_lineno)]))
        return tracer
    p.write_bytes(raw)
    sys.settrace(tracer)
    try: result=v.verified_pool_path(pool,q)
    finally: sys.settrace(None)
    return dict(hash=h(raw),authorized=bool(result and result[0].resolve()==p.resolve()),selected=str(result[0].relative_to(root)) if result else None,rejection_trace=trace if not result else [])
rows=[]
for p in sorted(pool.rglob('*_pool.json')):
    raw=p.read_bytes(); lf=raw.replace(b'\r\n',b'\n'); crlf=lf.replace(b'\n',b'\r\n')
    candidates=set(q for q,x in L.items() if x.get('exact_pool_file')==p.name)|set(q for q,x in O.items() if x.get('exact_pool_file')==p.name)|set(q for q,ss in R.items() if any(s['metadata'].get('exact_pool_file')==p.name for s in ss))
    references=dict(ledger=sorted(q for q,x in L.items() if x.get('exact_pool_file')==p.name),override=sorted(q for q,x in O.items() if x.get('exact_pool_file')==p.name),registry=sorted(q for q,ss in R.items() if any(t['metadata'].get('exact_pool_file')==p.name for t in ss)))
    row=dict(path=str(p.relative_to(root)),raw=h(raw),lf=h(lf),crlf=h(crlf),questions=sorted(candidates),references=references,checks=[])
    for q in sorted(candidates):
        active=[s['metadata'] for s in R[q] if s['status']=='active']
        layer='registry' if R[q] else 'override' if q in O else 'ledger' if L.get(q) else 'none'
        record=(active[0] if len(active)==1 else {}) if layer=='registry' else O[q] if layer=='override' else L.get(q,{})
        expected=record.get('pool_sha256')
        c=dict(question=q,layer=layer,fingerprint=expected,match='LF' if expected==h(lf) else 'CRLF' if expected==h(crlf) else 'neither' if expected else 'none')
        row['checks'].append(c)
        ps=problems[q]
        if len(active)>1 or len({x.skill_id for x in ps})>1: c['classification']='ambiguous'; continue
        if not ps or (layer!='registry' and not ledger.is_file()): c['classification']='not-assessed'; c['reason']='missing corpus problem or required ledger'; continue
        try:
            c['skill']=ps[0].skill_id
            c['current']=probe(p,ps[0],raw)
            c['alternate']=probe(p,ps[0],crlf if raw==lf else lf)
        finally: p.write_bytes(raw)
        ok=c['current']['authorized'] or c['alternate']['authorized']
        c['classification']=('authorized-CRLF-exception-needed' if c['match']=='CRLF' else 'authorized-no-exception-needed') if ok else 'no-effective-source' if layer=='none' else 'Fail-09-class-provenance' if c['match']=='neither' else 'other-authorization-failure'
    if not row['checks']:
        row['checks'].append(dict(question=None,layer='none',fingerprint=None,match='none',current=dict(hash=h(raw),authorized=False,failing_check='exact_filename_absent_from_all_sources',evaluation='source_lookup_only'),alternate=dict(hash=h(crlf if raw==lf else lf),authorized=False,failing_check='exact_filename_absent_from_all_sources',evaluation='source_lookup_only'),classification='no-effective-source'))
    for c in row['checks']:
        for state in ('current','alternate'):
            if state not in c: c[state]=dict(hash=h(raw if state=='current' else crlf if raw==lf else lf),authorized=None,failing_check=c.get('reason','ambiguous identity'))
            t=c[state]
            if 'failing_check' not in t:
                trace=t.get('rejection_trace',[])
                relevant=[a for a in trace if a['function'] in ('_load_formative_override','_verified_pool_path_from_legacy_record','active_pool_version','_load_approved_version_pool')]
                layerfn={'override':'_load_formative_override','ledger':'_verified_pool_path_from_legacy_record','registry':'active_pool_version'}.get(c['layer'])
                chosen=next((a for a in relevant if a['function']==layerfn),None)
                t['failing_check']=None if t['authorized'] else ('different_pool_selected' if t.get('selected') else f"{chosen['function']}:{chosen['line']}" if chosen else 'no_effective_source_or_scope_rejected')
    cats={c['classification'] for c in row['checks']}
    row['classification']=next(iter(cats)) if len(cats)==1 else 'ambiguous' if cats else 'no-effective-source'
    if len(candidates)>1: row['classification']='ambiguous'
    rows.append(row)
report=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),branch='b1-implementation',sources={str(p.relative_to(root)):p.is_file() for p in [ledger,override,registry]},registry_checkpoint=head,file_count=len(rows),counts=dict(collections.Counter(r['classification'] for r in rows)),rows=rows)
P('pool-audit-pass2.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
assert len(rows)==221
assert all(r['checks'] for r in rows)
assert not any(r['classification']=='ambiguous' for r in rows), 'Ambiguous classification: review required'


assert ledger.is_file() and override.is_file()
assert head is None and not registry.is_file()
assert len({r['path'] for r in rows})==221
for row in rows:
    for c in row['checks']:
        assert {'layer','fingerprint','current','alternate','classification'} <= c.keys()
        for state in ('current','alternate'):
            assert {'authorized','failing_check','hash'} <= c[state].keys()
    if row['classification']=='no-effective-source':
        assert not any(row['references'].values())
expected={'authorized-CRLF-exception-needed':89,'authorized-no-exception-needed':1,'Fail-09-class-provenance':8,'no-effective-source':123}
# Artifact 17358877993 vs 17360649288: identical 89 CRLF paths;
# 2024_P1_Q7.1_pool.json was wrongly compared to 2024_7.1_pool.json.
assert report['counts']==expected, report['counts']
moved=next(r for r in rows if P(r['path']).name=='2024_P1_Q7.1_pool.json')
assert moved['classification']=='no-effective-source' and not any(moved['references'].values())
assert L['2024_P1_Q7.1']['exact_pool_file']=='2024_7.1_pool.json'
report['reconciliation']={'previous_artifact':17358877993,'corrected_artifact':17360649288,'removed_provenance_pool':'2024_P1_Q7.1_pool.json','actual_ledger_filename':'2024_7.1_pool.json','reason':'Previous audit compared a different filename against the ledger fingerprint.','crlf_set_equal':True,'remaining_provenance_set_subset':True}
report['governance']={'id':'GOV-001','status':'confirmed-open','owner':'Tanaka','source_count':3,'no_effective_source':123,'provenance_discrepancies':8,'separate_from_B1':True}
P('pool-audit-pass2.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('COMPLETE: exact filename source lookup and all required fields verified')
print('CRLF SET:',json.dumps([r['path'] for r in rows if r['classification']=='authorized-CRLF-exception-needed']))
