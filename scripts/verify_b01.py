"""Read-only answer verification for the observed 2025 P1 B01 schemas.
Run from repository root, or pass the original review ZIP as argument.
No project imports, network, database, or content writes.
"""
import re,json,sys,zipfile,hashlib
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D, localcontext
from collections import Counter

def nums(s): return [int(x) for x in re.findall(r'-?\d+',s)]
def match(pattern,s):
 m=re.fullmatch(pattern,s)
 if not m: raise ValueError('Unrecognised question or answer format')
 return tuple(int(x) for x in m.groups())
I=r'(-?\d+)'
U=r'(\d+)'
def verify(q,s,a):
 s=s.strip(); a=a.strip()
 if q=='1.1.1':
  x,y=match(r'Solve for x: \(x \+ '+U+r'\)\(x - '+U+r'\) = 0\.',s)
  expected={-x,y}; actual=set(match(r'x\s*=\s*'+I+r' or x\s*=\s*'+I,a))
 elif q=='1.1.2':
  x,c,b=match(U+r'x\^2\+'+U+r'=-'+U+r'x, correct to two decimal places\.',s.removeprefix('Solve '))
  with localcontext() as ctx:
   ctx.prec=50; d=D(b*b-4*x*c).sqrt(); expected={((-D(b)+sign*d)/(2*x)).quantize(D('.01')) for sign in (-1,1)}
  m=re.fullmatch(r'x=(-?\d+\.\d{2}) or x=(-?\d+\.\d{2})',a)
  if not m: raise ValueError('Answer format')
  actual=set(map(D,m.groups()))
 elif q=='1.1.3':
  x,b=match(r'Solve the inequality '+U+r'x\^2>'+U+r'x\.',s)
  m=re.fullmatch(r'x<0 or x>(\d+(?:/\d+)?)',a)
  if not m: raise ValueError('Interval format')
  expected=F(b,x); actual=F(m[1])
 elif q=='1.1.4':
  x,b,c=match(r'Solve '+U+r'\*2\^\(2x\)-'+U+r'\*2\^x\+'+U+r'=0\.',s)
  actual=set(match(r'x='+I+r' or x='+I,a)); expected='two distinct roots satisfying equation'
  return len(actual)==2 and all(x*F(2)**(2*k)-b*F(2)**k+c==0 for k in actual),str(expected),str(actual)
 elif q=='1.1.5':
  c,=match(r'Solve sqrt\(1/sqrt\(x\)\+'+U+r'\)=1/sqrt\(x\)\.',s)
  m=re.fullmatch(r'x=(\d+(?:/\d+)?)',a)
  if not m: raise ValueError('Answer format')
  actual=F(m[1]); expected='positive x satisfying original equation'
  # y=1/sqrt(x)>0, y²-y=c. Rearranged y=1/x-c.
  y=1/actual-c
  return actual>0 and y>0 and y*y==1/actual,str(expected),str(actual)
 elif q=='1.2':
  b,c=match(r'Find x and y if x=y\+'+U+r' and 5xy=x\^2\+'+U+r'\.',s)
  x,y,u,v=match(r'\(x='+I+r', y='+I+r'\) or \(x='+I+r', y='+I+r'\)',a)
  return x!=u and all(j==k+b and 5*j*k==j*j+c for j,k in [(x,y),(u,v)]),'two distinct simultaneous solutions',a
 elif q=='2.1.1':
  b,c,d,t=match(r'The first three terms of an infinite geometric series are \(t \+ '+U+r'\), \(t - '+U+r'\), \(t \+ '+U+r'\), \.\.\. \. Show that t = '+I+r'\.',s)
  expected=F(c*c-b*d,2*c+b+d); actual,=match(r't = '+I,a)
  if t!=expected or t+b==0 or abs(F(t-c,t+b))>=1: return False,str(expected),a
 elif q=='2.1.2':
  m=re.fullmatch(r'For the geometric series in linked set \S+ with first three terms \((-?\d+)\) \+ \((-?\d+)\) \+ \((-?\d+)\) \+ \.\.\., calculate T_(\d+) and write your answer in the form b\^x\.',s)
  if not m: raise ValueError('GP format')
  b,c,d,n=map(int,m.groups()); r=F(c,b)
  m=re.fullmatch(r'T_(\d+) = (?:\((\d+/\d+)\)|(\d+))\^(-?\d+)',a)
  if not m: raise ValueError('Power format')
  expected=b*r**(n-1); actual=F(m[2] or m[3])**int(m[4]);
  if int(m[1])!=n or c*r!=d: return False,str(expected),a
 elif q=='2.1.3':
  m=re.fullmatch(r'For the infinite geometric series in linked set \S+ with first term (-?\d+) and common ratio (-?\d+/\d+), calculate the sum to infinity\.',s)
  if not m: raise ValueError('GP format')
  b,r=F(m[1]),F(m[2]); expected=b/(1-r); actual=F(a.removeprefix('S_inf = '))
  if abs(r)>=1: return False,'divergent',a
 elif q=='2.2.1':
  n,b,c,d,u,v=match(r'Given that the sum from p = k to '+U+r' of \('+U+r'p - '+U+r'\) is '+U+r', write down the difference between T_'+U+r' and T_'+U+r'\.',s)
  expected=b*(u-v); actual=int(a)
 elif q=='2.2.2':
  n,b,c,total=match(r'Given sum_\(p=k\)\^'+U+r' \('+U+r'p - '+U+r'\) = '+U+r', calculate k\.',s)
  if n>10000: raise ValueError('Index too large')
  expected={k for k in range(1,n+1) if (n-k+1)*(b*(k+n)-2*c)==2*total}; actual=set(match(r'k = '+U,a))
 elif q in ('3.1','3.2'):
  if q=='3.1': b,c,d=match(r'At the ends of seconds 1, 2 and 3, the torpedo depths are '+I+r' m, '+I+r' m and '+I+r' m\. Use the first-difference pattern to calculate the depth at the end of 5 seconds\.',s)
  else: b,c,d,u,v=match(r'The torpedo depths are T1='+I+r', T2='+I+r', T3='+I+r'\. Show that T_n=-n\^2\+'+I+r'n'+I+r'\.',s)
  A=F(d-2*c+b,2); B=c-b-3*A; C=b-A-B
  if q=='3.1': expected=25*A+5*B+C; actual,=match(r'T_5='+I,a)
  else:
   expected=(A,B,C); actual=(-1,*match(r'T_n=-n\^2\+'+I+r'n'+I,a))
   if expected!=(-1,u,v): return False,str(expected),s
 elif q in ('3.3','3.4'):
  if q=='3.3': b,c=match(r'Given T_n=-n\^2\+'+I+r'n'+I+r', calculate the maximum depth reached\.',s)
  else: b,c,d=match(r'Given T_n=-n\^2\+'+I+r'n'+I+r', find when the depth T3='+I+r' m occurs for the second time\.',s)
  if q=='3.3': expected=(F(b,2),F(b*b,4)+c); actual=match(r'n='+I+r'; maximum depth='+I+r' m',a)
  else: expected=b-3; actual,=match(r'n='+I+r' seconds',a)
  if q=='3.4' and (d!=-9+3*b+c or expected<=3): return False,str(expected),s
 else: raise ValueError('Unknown family')
 return expected==actual,str(expected),str(actual)

def main():
 if len(sys.argv)>1:
  with zipfile.ZipFile(sys.argv[1]) as z: files=[(n,z.read(n)) for n in z.namelist() if n.endswith('_pool.json')]
 else: files=[(str(p),p.read_bytes()) for p in Path('data/processed/tutor').rglob('2025_P1_Q*_pool.json')]
 counts=Counter(); families=Counter()
 for name,raw in files:
  m=re.search(r'2025_P1_Q([123](?:\.\d+)+)_pool\.json$',name)
  if not m: continue
  q=m[1]; payload=json.loads(raw.decode('utf-8-sig')); records=payload if isinstance(payload,list) else payload['variants']
  for r in records:
   try:
    ok,e,a=verify(q,r['variant_question'],r.get('expected_answer',r.get('expected'))); status='PASS' if ok else 'FAIL'
   except (ValueError,ArithmeticError,KeyError,TypeError) as exc: status='REVIEW'; e=str(exc); a=r.get('expected_answer',r.get('expected'))
   counts[status]+=1; families[q,status]+=1
   print(json.dumps(dict(family=q,id=r.get('variant_id'),status=status,computed=e,stored=a,pool_sha256=hashlib.sha256(raw).hexdigest()),ensure_ascii=True))
 print(json.dumps({'answer_checks':dict(counts),'families':{q:{s:n for (f,s),n in families.items() if f==q} for q,s in families},'full_certification':'NOT_PERFORMED'}))
if __name__=='__main__': main()
