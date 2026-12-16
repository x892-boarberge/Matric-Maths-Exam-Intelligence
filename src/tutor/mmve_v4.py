"""Strict independent real-set checks; unsupported syntax fails closed."""
import re
import sympy as s
from tutor.mmve_symbolic import parse, x, Unsupported, verify as old_symbolic

def relation(text):
    text=text.replace('≤','<=').replace('≥','>=').replace('−','-')
    parts=re.split(r'(<=|>=|<|>)',text)
    if len(parts) not in (3,5): raise Unsupported('relation syntax')
    result=s.S.Reals
    for i in range(0,len(parts)-2,2):
        a,h=parse(parts[i]); b,j=parse(parts[i+2]); op=parts[i+1]
        expr={'<':s.Lt,'>':s.Gt,'<=':s.Le,'>=':s.Ge}[op](a,b)
        result=result.intersect(s.solve_univariate_inequality(expr,x,relational=False) if expr not in (s.true,s.false) else (s.S.Reals if expr==s.true else s.S.EmptySet))-(h|j)
    return result

def answer_set(a):
    result=s.S.EmptySet
    for branch in re.split(r'\s+or\s+',a.strip().rstrip('.')):
        subset=s.S.Reals
        for part in re.split(r'\s+and\s+',branch): subset=subset.intersect(relation(part))
        result=result.union(subset)
    return result

def verify(q,a):
    if not isinstance(q,str) or not isinstance(a,str): raise Unsupported('missing text')
    q=q.strip(); a=a.strip()
    m=re.fullmatch(r'Solve(?: the inequality| for x)?\s*:?\s*(.+?)[.]?',q)
    if m and re.search('[<>≤≥]',m[1]):
        expected=relation(m[1]); actual=answer_set(a)
        return expected==actual,str(expected),a
    m=re.fullmatch(r'Solve(?: for x)?\s*:?\s*([^:]+?)(?:\s*\((?:2 dp|correct to TWO decimal places)\))?\.?',q)
    if m and m[1].count('=')==1 and not any(t in m[1] for t in ('<','>','≤','≥')):
        rounded=bool(re.search(r'\((?:2 dp|correct to TWO decimal places)\)',q))
        return old_symbolic('Solve'+(', correct to two decimal places' if rounded else '')+': '+m[1]+'.',a)
    m=re.fullmatch(r'Consider the (linear|quadratic) (?:number )?pattern ([-\d; ]+);?\s*\.\.\.\s*(?:Write down|Determine) T_(\d+)\.',q)
    if m:
        vals=[int(t) for t in m[2].split(';') if t.strip()]; n=int(m[3]);
        if len(vals)!=3 or not 1<=n<=100000: raise Unsupported('pattern bounds')
        d=vals[1]-vals[0]; dd=vals[2]-2*vals[1]+vals[0]
        if (m[1]=='linear' and dd!=0) or (m[1]=='quadratic' and dd==0): raise Unsupported('inconsistent pattern')
        expected=vals[0]+(n-1)*d+(n-1)*(n-2)//2*dd
        t=re.fullmatch(r'T_(\d+)\s*=\s*(-?\d+)',a)
        if not t: raise Unsupported('term answer syntax')
        return int(t[1])==n and int(t[2])==expected,str(expected),a
    raise Unsupported('unsupported v4 format')
