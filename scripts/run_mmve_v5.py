"""Read-only scan of explicit directory or ZIP. No certification promotion."""
import sys,json,hashlib,zipfile,argparse
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from tutor.mmve_text import verify as baseline
from tutor.mmve_extended import verify as extended
from tutor.mmve_symbolic import verify as symbolic, Unsupported
from tutor.mmve_v4 import verify as strict
from tutor.mmve_b02 import expected as b02_expected, check as b02_check
from tutor.mmve_b01_sequences import check as sequence_check
def verify(q,a):
    try: e=b02_expected(q)
    except (ValueError, AttributeError, TypeError, IndexError, StopIteration): pass
    else: return b02_check(q,a),e,a
    try: ok=sequence_check(q,a)
    except (ValueError, AssertionError, ArithmeticError, AttributeError, TypeError): pass
    else: return ok,"independent sequence calculation",a
    try: return strict(q,a)
    except Unsupported: pass
    try: return symbolic(q,a)
    except Unsupported: pass
    try: return extended(q,a)
    except (ValueError,ArithmeticError,TypeError): return baseline(q,a)

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('source',nargs='?',default='data/processed/tutor/variant_pools'); args=parser.parse_args()
    path=Path(args.source)
    if path.is_file():
        with zipfile.ZipFile(path) as z: files=[(n,z.read(n)) for n in z.namelist() if n.endswith('_pool.json')]
    elif path.is_dir(): files=[(str(p),p.read_bytes()) for p in sorted(path.rglob('*_pool.json'))]
    else: parser.error('source missing')
    counts=Counter(); errors=0
    for name,raw in files:
        try:
            data=json.loads(raw.decode('utf-8-sig')); rows=data if isinstance(data,list) else data['variants']
            if not isinstance(rows,list): raise ValueError('invalid variants container')
        except (ValueError,KeyError,TypeError) as exc:
            errors+=1; print(json.dumps(dict(pool=name,error=str(exc)))); continue
        for i,r in enumerate(rows):
            try:
                if not isinstance(r,dict): raise ValueError('invalid record')
                ok,e,a=verify(r['variant_question'],r.get('expected_answer',r.get('expected'))); status='PASS' if ok else 'FAIL'
            except (ValueError,ArithmeticError,KeyError,TypeError,AttributeError) as exc: status='REVIEW'; e=str(exc); a=None
            counts[status]+=1
            print(json.dumps(dict(pool=name,index=i,id=r.get('variant_id') if isinstance(r,dict) else None,status=status,computed=e,stored=a,question=r.get("variant_question") if isinstance(r,dict) else None,original_answer=r.get("expected_answer",r.get("expected")) if isinstance(r,dict) else None,pool_sha256=hashlib.sha256(raw).hexdigest(),certification='NOT_PERFORMED')))
    print(json.dumps(dict(answer_checks=dict(counts),pool_errors=errors,pools=len(files),certification='NOT_PERFORMED')))
    return 2 if errors or not files or not counts else 0
if __name__=='__main__': sys.exit(main())
