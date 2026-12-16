import re,json
from fractions import Fraction as F
from collections import Counter

def check(q,a):
 m=re.fullmatch(r'For the (?:infinite )?geometric series (\d+) \+ \((-?\d+)\) \+ (\d+) \+ \.\.\., (.*)\.',q)
 if m:
  u,v,w=map(int,m.groups()[:3]); r=F(v,u); assert v*r==w
  t=re.fullmatch(r'calculate T_(\d+) and write your answer in the form b\^x',m[4])
  if t:
   n=int(t[1]); z=re.fullmatch(r'T_(\d+) = \((\d+/\d+)\)\^(-?\d+)',a); return bool(z and int(z[1])==n and F(z[2])**int(z[3])==u*r**(n-1))
  assert m[4]=='calculate the sum to infinity' and abs(r)<1
  return F(a.removeprefix('S_inf = '))==u/(1-r)
 m=re.fullmatch(r'Given that the sum from p = k to (\d+) of \((\d+)p([+-]\d+)\) is (\d+), write down the difference between T_(\d+) and T_(\d+)\.',q)
 if m:
  N,d,c,S,i,j=map(int,m.groups());return F(a)==d*(i-j)
 m=re.fullmatch(r'Given sum_\(p=k\)\^(\d+) \((\d+)p([+-]\d+)\) = (\d+), calculate k\.',q)
 if m:
  N,d,c,S=map(int,m.groups()); ks=[k for k in range(1,N+1) if sum(d*p+c for p in range(k,N+1))==S];return ks==[int(a.removeprefix('k = '))]
 m=re.fullmatch(r'At the ends of seconds 1, 2 and 3, the torpedo depths follow a quadratic pattern: (\d+) m, (\d+) m and (\d+) m\. (.*)\.',q)
 if m:
  u,v,w=map(int,m.groups()[:3]); A=F(w-2*v+u,2); B=v-u-3*A; C=u-A-B
  if m[4]=='Calculate the depth at the end of 5 seconds':return F(a.removeprefix('T_5='))==25*A+5*B+C
  def coeff(s):
   z=re.fullmatch(r'T_n=([+-]?\d*)n\^2([+-]\d+)n([+-]\d+)',s); assert z;return (F({'-':'-1','+':'1','':'1'}.get(z[1],z[1])),F(z[2]),F(z[3]))
  return coeff(m[4].removeprefix('Show that '))==coeff(a)==(A,B,C)
 raise ValueError('unsupported')
if __name__=='__main__':
 import sys
 counts=Counter()
 for l in open(sys.argv[1],encoding='utf-8-sig'):
  x=json.loads(l)
  if x.get('status')!='REVIEW':continue
  try: ok=check(x['question'],x['original_answer']); status='PASS' if ok else 'FAIL'
  except Exception as e:status='REVIEW'; print(x['id'],str(e))
  counts[status]+=1
 print(dict(counts))
