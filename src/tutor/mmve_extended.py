"""Strict semantic adapters; no eval, no stored parameters as solution inputs."""
import re, math
from fractions import Fraction as F
from decimal import Decimal, localcontext
N=r'(-?\d+(?:/\d+|\.\d+)?)'
I=r'(-?\d+)'
def verify(q,a):
 if not isinstance(q,str) or not isinstance(a,str): raise ValueError('missing text answer')
 q=q.strip(); a=a.strip()
 if len(q)>4000 or len(a)>1000 or any(len(x)>30 for x in re.findall(r'\d+',q+a)): raise ValueError('bounds')
 def m(p): return re.fullmatch(p,q,re.I)
 def scalar(expected,pattern):
  t=re.fullmatch(pattern,a,re.I)
  if not t: raise ValueError('answer syntax')
  return F(t[1])==expected,str(expected),a
 if t:=m(r'The first term of an arithmetic series is '+I+r'\. Its common difference is '+I+r', and it contains '+I+r' terms\. Calculate its sum\.'):
  b,d,n=map(int,t.groups()); return scalar(F(n*(2*b+(n-1)*d),2),rf'S_{n}\s*=\s*{N}')
 if t:=m(r'Given the arithmetic sequence T_p = '+I+r'p ([+-]) (\d+), write down the difference between T_(\d+) and T_(\d+)\.'):
  d,_,c,u,v=t.groups(); return scalar(F(int(d)*(int(u)-int(v))),N)
 if t:=m(r'For f\(x\)=\('+N+r'\)\^x - (\d+), write down its range\.'):
  b,c=map(F,t.groups());
  if b<=0 or b==1: raise ValueError("invalid base")
  return scalar(-c,r'y\s*>\s*'+N)
 if t:=m(r'For f\(x\)=a/\(x\+p\)\+q with domain excluding x='+I+r', write down p\.'):
  return scalar(-F(t[1]),r'p\s*=\s*'+N)
 if t:=m(r'For the downward parabola f\(x\)=-'+N+r'\*\(x[+-]\d+\)\^2([+-]\d+), write its range\.'):
  if F(t[1])<=0: raise ValueError('not downward')
  return scalar(F(t[2]),r'y\s*(?:<=|≤)\s*'+N)
 if t:=m(r'The \d+ y-observations are ([\d, -]+)\. Find their arithmetic mean to two decimal places\.'):
  vals=list(map(int,t[1].split(','))); expected=F(sum(vals),len(vals)); return rounded(expected,r'mean\s*=\s*'+N,a)
 if t:=m(r'A data set is ([\d, -]+)\. If '+I+r' is added to every observation, state the effect on the standard deviation\.'):
  if a=='The standard deviation is unchanged.': return True,'unchanged',a
  raise ValueError('unrecognised explanation')
 if t:=m(r'A regression line is y_hat='+N+r' ([+-]) '+N+r'x\. Predict y when x='+N+r'\.'):
  b,s,c,x=t.groups(); return rounded(F(b)+(1 if s=='+' else -1)*F(c)*F(x),r'y_hat\s*=\s*'+N,a)
 if t:=m(r'Triangle ACD has A in quadrant II, C\('+I+';'+I+r'\), D\('+I+';'+I+r'\), and B\('+I+';'+I+r'\) on DC\. Calculate the gradient of DC\.'):
  x,y,u,v,b,c=map(int,t.groups()); slope=F(v-y,u-x)
  if c-y!=slope*(b-x): raise ValueError('inconsistent collinearity')
  return scalar(slope,r'm_DC\s*=\s*'+N)
 if t:=m(r'Let A be the counter-clockwise directed angle from the positive x-axis to point P\('+I+';'+I+r'\)\. Determine cos (2A|A) without using a calculator\.'):
  x,y=map(int,t.groups()[:2]); r=x*x+y*y
  if not r: raise ValueError('undefined angle')
  if t[3]=='2A': return scalar(F(x*x-y*y,r),r'cos 2A\s*=\s*'+N)
  if math.isqrt(r)**2==r: return scalar(F(x,math.isqrt(r)),r'cos A\s*=\s*'+N)
 if t:=m(r'For g\(x\)=cos\((\d+) x\)\+1, write down the period\.'):
  return scalar(F(360,int(t[1])),r'period\s*=\s*'+N+r' degrees')
 if t:=m(r'(\d+) runners\. Bongi immediately after Andrew\. Total ways\?'):
  n=int(t[1]);
  if not 2<=n<=100: raise ValueError('runner bounds')
  return scalar(F(math.factorial(n-1)),N)
 if t:=m(r'A savings deposit of R'+N+r' earns '+N+r'% p\.a\., compounded quarterly, for (\d+) years\. Calculate the accumulated amount\.'):
  p,r,n=map(F,t.groups());
  if not 0<=n<=100: raise ValueError('term bounds')
  return rounded(p*(1+r/400)**int(4*n),r'A=R'+N,a)
 if t:=m(r"Determine f'\(x\) from first principles if f\(x\)="+I+r'x([+-]\d+)\.'):
  return scalar(F(t[1]),r"f'\(x\)="+N)
 if t:=m(r'For f\(x\)='+I+r'x\^3([+-]\d+)x\^2([+-]\d+)x, for which values of x is f concave down\?'):
  b,c,d=map(int,t.groups()); return scalar(F(-c,3*b),r'x\s*'+('<' if b>0 else '>')+r'\s*'+N)
 raise ValueError('unsupported semantic format')
def rounded(expected,pattern,a):
 t=re.fullmatch(pattern,a,re.I)
 if not t: raise ValueError('answer syntax')
 with localcontext() as ctx:
  ctx.prec=60
  value=(Decimal(expected.numerator)/Decimal(expected.denominator)).quantize(Decimal('.01'))
 return F(value)==F(t[1]),str(value),a
