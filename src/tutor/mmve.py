"""MMVE v0.1: exact arithmetic kernels, independent of exam identity.
No evaluation of arbitrary expressions. Unsupported inputs must remain REVIEW.
"""
from fractions import Fraction as F
from math import comb

def ap_term(a,d,n):
    if type(n) is not int or n<1: raise ValueError('positive integer index required')
    return F(a)+(n-1)*F(d)

def ap_sum(a,d,n):
    if type(n) is not int or n<1: raise ValueError('positive integer count required')
    return n*(2*F(a)+(n-1)*F(d))/2

def affine_sum(m,c,k,n):
    if not 1<=k<=n: raise ValueError('invalid summation bounds')
    return ap_sum(F(m)*k+F(c),m,n-k+1)

def affine_start_indices(m,c,n,total):
    if type(n) is not int or not 1<=n<=10000: raise ValueError('unsupported upper index')
    return {k for k in range(1,n+1) if affine_sum(m,c,k,n)==F(total)}

def gp_term(a,r,n):
    if type(n) is not int or not 1<=n<=10000: raise ValueError('unsupported index')
    return F(a)*F(r)**(n-1)

def gp_infinite(a,r):
    if abs(F(r))>=1: raise ValueError('ratio outside convergence contract')
    return F(a)/(1-F(r))

def quadratic_pattern(t1,t2,t3):
    a=F(t3-2*t2+t1,2); b=F(t2-t1)-3*a
    return a,b,F(t1)-a-b

def quadratic_vertex(a,b,c):
    a,b,c=map(F,(a,b,c))
    if not a: raise ValueError('not quadratic')
    x=-b/(2*a); return x,a*x*x+b*x+c

def squared_distance(p,q):
    if len(p)!=2 or len(q)!=2: raise ValueError('2D points required')
    return sum((F(a)-F(b))**2 for a,b in zip(p,q))

def mean(values):
    values=list(map(F,values))
    if not values: raise ValueError('empty sample')
    return sum(values)/len(values)

def compound_amount(principal,rate,periods):
    if type(periods) is not int or not 0<=periods<=10000 or F(rate)<=-1: raise ValueError('unsupported finance parameters')
    return F(principal)*(1+F(rate))**periods

def polynomial_derivative(coefficients):
    return tuple(i*F(c) for i,c in enumerate(coefficients) if i)

def combinations(n,r):
    if type(n) is not int or type(r) is not int or not 0<=r<=n<=10000: raise ValueError('invalid counting parameters')
    return comb(n,r)
