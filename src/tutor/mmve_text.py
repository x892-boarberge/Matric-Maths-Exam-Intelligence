"""Read-only answer verification for the observed 2025 P1 B01 schemas.
Run from repository root, or pass the original review ZIP as argument.
No project imports, network, database, or content writes.
"""
import re,json,sys,zipfile,hashlib
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D, localcontext
from collections import Counter
from tutor.mmve import affine_start_indices, gp_term, gp_infinite, quadratic_pattern, quadratic_vertex

def nums(s): return [int(x) for x in re.findall(r'-?\d+',s)]
def match(pattern,s):
 m=re.fullmatch(pattern,s)
 if not m: raise ValueError('Unrecognised question or answer format')
 return tuple(int(x) for x in m.groups())
I=r'(-?\d+)'
U=r'(\d+)'
ROUTES = [('Solve for x: \\(x \\+', 'factored_roots'), ('Solve \\d+x\\^2\\+', 'rounded_quadratic'), ('Solve the inequality ', 'quadratic_inequality'), ('Solve \\d+\\*2\\^', 'exponential_quadratic'), ('Solve sqrt\\(', 'radical_equation'), ('Find x and y if ', 'simultaneous_equations'), ('The first three terms of an infinite geometric series ', 'gp_parameter'), ('For the geometric series in linked set ', 'gp_term'), ('For the infinite geometric series in linked set ', 'gp_infinite'), ('Given that the sum from p = k ', 'ap_difference'), ('Given sum_\\(p=k\\)', 'ap_start'), ('At the ends of seconds ', 'quadratic_pattern_term'), ('The torpedo depths are ', 'quadratic_pattern_formula'), ('Given T_n=.*calculate the maximum depth', 'quadratic_maximum'), ('Given T_n=.*find when the depth', 'quadratic_repeat')]

def verify(s,a):
 s=s.strip(); a=a.strip()
 if len(s)>4000 or len(a)>1000 or any(len(v)>30 for v in re.findall(r"\d+",s+a)): raise ValueError("input exceeds supported bounds")
 q=next((kind for pattern,kind in ROUTES if re.match(pattern,s)),None)
 if q=='factored_roots':
  x,y=match(r'Solve for x: \(x \+ '+U+r'\)\(x - '+U+r'\) = 0\.',s)
  expected={-x,y}; actual=set(match(r'x\s*=\s*'+I+r' or x\s*=\s*'+I,a))
 elif q=='rounded_quadratic':
  x,c,b=match(U+r'x\^2\+'+U+r'=-'+U+r'x, correct to two decimal places\.',s.removeprefix('Solve '))
  with localcontext() as ctx:
   ctx.prec=50; d=D(b*b-4*x*c).sqrt(); expected={((-D(b)+sign*d)/(2*x)).quantize(D('.01')) for sign in (-1,1)}
  m=re.fullmatch(r'x=(-?\d+\.\d{2}) or x=(-?\d+\.\d{2})',a)
  if not m: raise ValueError('Answer format')
  actual=set(map(D,m.groups()))
 elif q=='quadratic_inequality':
  x,b=match(r'Solve the inequality '+U+r'x\^2>'+U+r'x\.',s)
  m=re.fullmatch(r'x<0 or x>(\d+(?:/\d+)?)',a)
  if not m: raise ValueError('Interval format')
  expected=F(b,x); actual=F(m[1])
 elif q=='exponential_quadratic':
  x,b,c=match(r'Solve '+U+r'\*2\^\(2x\)-'+U+r'\*2\^x\+'+U+r'=0\.',s)
  actual=set(match(r'x='+I+r' or x='+I,a)); expected='two distinct roots satisfying equation'
  if any(abs(k)>10000 for k in actual): raise ValueError("exponent outside supported bounds")
  return len(actual)==2 and all(x*F(2)**(2*k)-b*F(2)**k+c==0 for k in actual),str(expected),str(actual)
 elif q=='radical_equation':
  c,=match(r'Solve sqrt\(1/sqrt\(x\)\+'+U+r'\)=1/sqrt\(x\)\.',s)
  m=re.fullmatch(r'x=(\d+(?:/\d+)?)',a)
  if not m: raise ValueError('Answer format')
  actual=F(m[1]); expected='positive x satisfying original equation'
  # y=1/sqrt(x)>0, y²-y=c. Rearranged y=1/x-c.
  y=1/actual-c
  return actual>0 and y>0 and y*y==1/actual,str(expected),str(actual)
 elif q=='simultaneous_equations':
  b,c=match(r'Find x and y if x=y\+'+U+r' and 5xy=x\^2\+'+U+r'\.',s)
  x,y,u,v=match(r'\(x='+I+r', y='+I+r'\) or \(x='+I+r', y='+I+r'\)',a)
  return x!=u and all(j==k+b and 5*j*k==j*j+c for j,k in [(x,y),(u,v)]),'two distinct simultaneous solutions',a
 elif q=='gp_parameter':
  b,c,d,t=match(r'The first three terms of an infinite geometric series are \(t \+ '+U+r'\), \(t - '+U+r'\), \(t \+ '+U+r'\), \.\.\. \. Show that t = '+I+r'\.',s)
  expected=F(c*c-b*d,2*c+b+d); actual,=match(r't = '+I,a)
  if t!=expected or t+b==0 or abs(F(t-c,t+b))>=1: return False,str(expected),a
 elif q=='gp_term':
  m=re.fullmatch(r'For the geometric series in linked set \S+ with first three terms \((-?\d+)\) \+ \((-?\d+)\) \+ \((-?\d+)\) \+ \.\.\., calculate T_(\d+) and write your answer in the form b\^x\.',s)
  if not m: raise ValueError('GP format')
  b,c,d,n=map(int,m.groups()); r=F(c,b)
  m=re.fullmatch(r'T_(\d+) = (?:\((\d+/\d+)\)|(\d+))\^(-?\d+)',a)
  if not m: raise ValueError('Power format')
  expected=gp_term(b,r,n); actual=F(m[2] or m[3])**int(m[4]);
  if int(m[1])!=n or c*r!=d: return False,str(expected),a
 elif q=='gp_infinite':
  m=re.fullmatch(r'For the infinite geometric series in linked set \S+ with first term (-?\d+) and common ratio (-?\d+/\d+), calculate the sum to infinity\.',s)
  if not m: raise ValueError('GP format')
  b,r=F(m[1]),F(m[2]); expected=gp_infinite(b,r); actual=F(a.removeprefix('S_inf = '))
  if abs(r)>=1: return False,'divergent',a
 elif q=='ap_difference':
  n,b,sign,c,d,u,v=re.fullmatch(r'Given that the sum from p = k to '+U+r' of \('+U+r'p ([+-]) '+U+r'\) is '+U+r', write down the difference between T_'+U+r' and T_'+U+r'\.',s).groups()
  n,b,c,d,u,v=map(int,(n,b,c,d,u,v)); c=c if sign=='+' else -c
  if not affine_start_indices(b,c,n,d): return False,'no admissible start index',a
  expected=b*(u-v); actual=int(a)
 elif q=='ap_start':
  n,b,sign,c,total=re.fullmatch(r'Given sum_\(p=k\)\^'+U+r' \('+U+r'p ([+-]) '+U+r'\) = '+U+r', calculate k\.',s).groups()
  n,b,c,total=map(int,(n,b,c,total)); c=c if sign=='+' else -c
  expected=affine_start_indices(b,c,n,total); actual=set(match(r'k = '+U,a))
 elif q in ('quadratic_pattern_term','quadratic_pattern_formula'):
  if q=='quadratic_pattern_term': b,c,d=match(r'At the ends of seconds 1, 2 and 3, the torpedo depths are '+I+r' m, '+I+r' m and '+I+r' m\. Use the first-difference pattern to calculate the depth at the end of 5 seconds\.',s)
  else: b,c,d,u,v=match(r'The torpedo depths are T1='+I+r', T2='+I+r', T3='+I+r'\. Show that T_n=-n\^2\+'+I+r'n'+I+r'\.',s)
  A,B,C=quadratic_pattern(b,c,d)
  if q=='quadratic_pattern_term': expected=25*A+5*B+C; actual,=match(r'T_5='+I,a)
  else:
   expected=(A,B,C); actual=(-1,*match(r'T_n=-n\^2\+'+I+r'n'+I,a))
   if expected!=(-1,u,v): return False,str(expected),s
 elif q in ('quadratic_maximum','quadratic_repeat'):
  if q=='quadratic_maximum': b,c=match(r'Given T_n=-n\^2\+'+I+r'n'+I+r', calculate the maximum depth reached\.',s)
  else: b,c,d=match(r'Given T_n=-n\^2\+'+I+r'n'+I+r', find when the depth T3='+I+r' m occurs for the second time\.',s)
  if q=='quadratic_maximum': expected=quadratic_vertex(-1,b,c); actual=match(r'n='+I+r'; maximum depth='+I+r' m',a)
  else: expected=b-3; actual,=match(r'n='+I+r' seconds',a)
  if q=='quadratic_repeat' and (d!=-9+3*b+c or expected<=3): return False,str(expected),s
 else: raise ValueError('Unknown family')
 return expected==actual,str(expected),str(actual)

