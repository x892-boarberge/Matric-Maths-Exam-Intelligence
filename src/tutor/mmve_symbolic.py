"""Restricted rational-expression parser. No eval or sympify of input."""
import re
import sympy as s
x=s.Symbol('x',real=True)
class Unsupported(ValueError): pass

def parse(text):
    if not isinstance(text,str) or len(text)>250: raise Unsupported('expression bounds')
    text=text.strip().replace('−','-').replace('^','**')
    tokens=re.findall(r'\d+(?:\.\d+)?|x|\*\*|[()+*/-]',text)
    if ''.join(tokens)!=re.sub(r'\s+','',text) or len(tokens)>100: raise Unsupported('unsupported token')
    ts=[]
    for t in tokens:
        if ts and (ts[-1]=='x' or ts[-1]==')' or ts[-1][0].isdigit()) and (t in ('x','(') or t[0].isdigit()):
            if ts[-1][0].isdigit() and t[0].isdigit(): raise Unsupported('adjacent numbers')
            ts.append('*')
        ts.append(t)
    i=0; holes=set()
    def take(t):
        nonlocal i
        if i<len(ts) and ts[i]==t: i+=1; return True
        return False
    def exclude(v):
        n=s.fraction(s.cancel(v))[0]; p=s.Poly(n,x)
        if p.is_zero or p.degree()>4: raise Unsupported('denominator bounds')
        holes.update(s.solveset(n,x,domain=s.S.Reals))
    def atom():
        nonlocal i
        if take('('):
            v=expr()
            if not take(')'): raise Unsupported('missing parenthesis')
        elif take('x'): v=x
        elif i<len(ts) and ts[i][0].isdigit():
            if len(ts[i])>15: raise Unsupported('number bounds')
            v=s.Rational(ts[i]); i+=1
        else: raise Unsupported('expected atom')
        if take('**'):
            par=take('('); neg=take('-')
            if i>=len(ts) or not ts[i].isdigit(): raise Unsupported('integer powers only')
            n=int(ts[i]); i+=1
            if par and not take(')'): raise Unsupported('power parenthesis')
            if n>8: raise Unsupported('power bounds')
            if neg: exclude(v); n=-n
            if abs(n)*max(0,s.Poly(s.fraction(s.cancel(v))[0],x).degree(),s.Poly(s.fraction(s.cancel(v))[1],x).degree())>8: raise Unsupported('intermediate degree bounds')
            if v.is_number and abs(v)>10**20: raise Unsupported('numeric power bounds')
            v=v**n
        return v
    def unary():
        if take('-'): return -unary()
        if take('+'): return unary()
        return atom()
    def term():
        v=unary()
        while i<len(ts) and ts[i] in ('*','/'):
            div=take('/');
            if not div: take('*')
            w=unary()
            if div: exclude(w); v=v/w
            else: v=v*w
        return v
    def expr():
        v=term()
        while i<len(ts) and ts[i] in ('+','-'):
            minus=take('-')
            if not minus: take('+')
            w=term(); v=v-w if minus else v+w
        return v
    v=expr()
    if i!=len(ts): raise Unsupported('trailing tokens')
    n,d=s.fraction(s.cancel(v))
    if max(s.Poly(n,x).degree(),s.Poly(d,x).degree())>8: raise Unsupported('degree bounds')
    return s.cancel(v),s.FiniteSet(*holes)

def verify(q,a):
    if not isinstance(q,str) or not isinstance(a,str): raise Unsupported('missing text')
    q=q.strip(); a=a.strip()
    m=re.fullmatch(r'(?:Differentiate (?:[fg]\(x\)|y)\s*=|Determine [fg]\x27\(x\) (?:from first principles )?if [fg]\(x\)\s*=|Use first principles to differentiate [fg]\(x\)\s*=)\s*(.+)\.',q)
    if m:
        v,h=parse(m[1]); t=re.fullmatch(r"(?:[fg]'\(x\)|dy/dx)\s*=\s*(.+)",a)
        if not t: raise Unsupported('derivative answer format')
        w,j=parse(t[1]); expected=s.diff(v,x)
        # Domain inherited from original function; extra holes not permitted.
        return bool(s.cancel(expected-w)==0 and j.is_subset(h)),str(expected),a
    m=re.fullmatch(r'Solve(?: for x)?(?:, correct to two decimal places)?:\s*(.+)=(.+)\.',q)
    if m:
        l,h=parse(m[1]); r,j=parse(m[2]); n=s.fraction(s.cancel(l-r))[0]
        if s.Poly(n,x).degree() not in (1,2): raise Unsupported('equation degree')
        roots=s.solveset(n,x,domain=s.S.Reals)-(h|j)
        parts=re.split(r'\s+or\s+',a); vals=[]
        for part in parts:
            t=re.fullmatch(r'x\s*=\s*(.+)',part)
            if not t: raise Unsupported('root answer format')
            v,k=parse(t[1]);
            if v.free_symbols or k: raise Unsupported('nonconstant root')
            vals.append(v)
        if 'two decimal places' in q:
            from decimal import Decimal,ROUND_HALF_UP
            roots=s.FiniteSet(*(s.Rational(str(Decimal(str(s.N(v,40))).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))) for v in roots))
        return s.FiniteSet(*vals)==roots,str(roots),a
    raise Unsupported('unsupported symbolic question')
