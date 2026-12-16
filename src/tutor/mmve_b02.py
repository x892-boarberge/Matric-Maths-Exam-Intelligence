import ast,re,json,sys,hashlib
from pathlib import Path
from collections import Counter
import sympy as S
x=S.Symbol('x',real=True)
def expr(s):
 def walk(n):
  if isinstance(n,ast.Constant) and type(n.value)==int and abs(n.value)<1000000:return S.Integer(n.value)
  if isinstance(n,ast.Name) and n.id=='x':return x
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):return (-1 if isinstance(n.op,ast.USub) else 1)*walk(n.operand)
  if isinstance(n,ast.BinOp):
   a,b=walk(n.left),walk(n.right)
   if isinstance(n.op,ast.Add):return a+b
   if isinstance(n.op,ast.Sub):return a-b
   if isinstance(n.op,ast.Mult):return a*b
   if isinstance(n.op,ast.Div):return a/b
   if isinstance(n.op,ast.Pow) and b.is_Integer and abs(b)<=4:return a**b
  raise ValueError('unsupported expression')
 if len(s)>200:raise ValueError('too long')
 return walk(ast.parse(s.replace('^','**').strip(),mode='eval').body)
def fmt(v):return str(v).replace('**','^')
def expected(q):
 m=re.search(r'log_\(1/(\d+)\)\(x-(\d+)\)',q)
 if m:
  b,h=map(int,m.groups())
  if 'calculate t' in q:
   X=int(re.search(r'\((\d+);t\)',q)[1]);p=next(p for p in range(1,10) if b**p==X-h);return f't={-p}'
  if 'x-intercept A' in q:return f'A=({h+1};0)'
  if 'inverse in the form' in q:return f'y={h}+(1/{b})^x'
  if 'asymptote of its inverse' in q:return f'y={h}'
  if 'sketch its inverse' in q:return f'decreasing exponential; y={h}; y-intercept (0;{h+1}); point (-1;{h+b}); no x-intercept'
 m=re.fullmatch(r'Translate f\^\(-1\)\(x\)=(\d+)\+\(1/(\d+)\)\^x (\d+) units right to form H\. Determine the y-values when x>0\.',q)
 if m:
  h,b,s=map(int,m.groups());return f'{h}<y<{h+b**s}'
 m=re.fullmatch(r'Let g\(x\)=x\+c and f\(x\)=a/\(x-(\d+)\)\+q\. The vertical asymptote of f meets g on the x-axis\. Write the x-intercept of g\.',q)
 if m:return f'({m[1]};0)'
 m=re.search(r'The horizontal asymptote meets g at x=(\d+)\. The curves intersect at x=0 and x=(\d+)\.',q)
 if m:
  j,k=map(int,m.groups());c=j-k;a=-j*c;return f'a={a}; q={j+c}; f(x)='+fmt(j+c+a/(x+c))
 m=re.fullmatch(r'A parabola has vertex \((-?\d+);(-?\d+)\) and passes through \((-?\d+);(-?\d+)\)\. Derive its equation in expanded form\.',q)
 if m:
  h,k,u,v=map(int,m.groups());return 'f(x)='+fmt(S.expand(k+S.Rational(v-k,(u-h)**2)*(x-h)**2))
 m=re.match(r'(?:For|Given) f\(x\)=(.*?)(?:, g\(x\)=| and g\(x\)=)(.*?), (.*)',q)
 if m:
  f,g=expr(m[1]),expr(m[2]);tail=m[3]
  if 'solve g(x)<=f(x)' in tail:
   sol=S.solve_univariate_inequality(g<=f,x,relational=False);return f'{sol.start}<x<={sol.end}' if isinstance(sol,S.Interval) and sol.left_open and not sol.right_open else str(sol)
  if 'Calculate MT' in tail:return 'MT='+str(abs(min(S.solve(f,x))-S.solve(g,x)[0]))
  if 'translation of g' in tail:
   h=S.solve(S.denom(S.together(f)),x)[0];k=S.limit(f,x,S.oo);assert S.diff(g,x)==1 and S.limit((x-h)*(f-k),x,h)>0;delta=k-h-g.subs(x,0);return f'Translate g {"down" if delta<0 else "up"} {abs(delta)} units'
 m=re.match(r'For ([fg])\(x\)=(.*?), (.*)',q)
 if m:
  f=expr(m[2]);tail=m[3]
  if 'domain' in tail:return 'x in R, x != '+str(S.solve(S.denom(S.together(f)),x)[0])
  if 'range' in tail:return 'y<='+str(f.subs(x,S.solve(S.diff(f,x),x)[0]))
  if 'solve f(x)<' in tail:
   k=int(re.search(r'<(-?\d+)',tail)[1]);a,b=sorted(S.solve(f-k,x));return f'x<{a} or x>{b}'
  if 'tangent' in tail:
   u,v=map(int,re.search(r'\((-?\d+);(-?\d+)\)',tail).groups());assert f.subs(x,u)==v;return 'y='+fmt(S.expand(v+S.diff(f,x).subs(x,u)*(x-u)))
 raise ValueError('unsupported question')
def check(q,a):
 e=expected(q)
 if e==a:return True
 if "log_(" in q:return False
 for prefix in ['y=','f(x)=']:
  if e.startswith(prefix) and a.startswith(prefix):return S.simplify(expr(e[len(prefix):])-expr(a[len(prefix):]))==0
 if e.startswith('a=') and a.startswith('a='):
  u,v=e.split('; f(x)=');w,z=a.split('; f(x)=');return u==w and S.simplify(expr(v)-expr(z))==0
 return False
if __name__=='__main__':
 counts=Counter(); mutations=0
 for p in sorted(Path(sys.argv[1]).glob('*_pool.json')):
  rows=json.loads(p.read_text(encoding='utf-8-sig'))['variants'];c=Counter()
  for r in rows:
   q,a=r['variant_question'],r['expected_answer']
   try:
    ok=check(q,a);status='PASS' if ok else 'FAIL'
    if ok:
     bad=re.sub(r'\d+',lambda m:str(int(m[0])+1),a,count=1);assert bad!=a and not check(q,bad);mutations+=1
    else:print(r['variant_id'],a,expected(q))
   except Exception as exc:status='REVIEW';print(r['variant_id'],str(exc))
   c[status]+=1
  counts.update(c);print(p.name,dict(c))
 print(json.dumps(dict(answer_checks=counts,mutation_rejections=mutations,certification='NOT_PERFORMED')))
