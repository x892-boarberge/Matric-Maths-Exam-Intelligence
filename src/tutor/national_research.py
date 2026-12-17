"""Streaming nested Gaussian research model. No publication authorization."""
from collections import defaultdict
import math
import numpy as np
from scipy.optimize import minimize

NAMES=("province","district","school","classroom","residual")

class NationalREML:
    def __init__(self):
        self.leaves={}
        self.n=0

    def add(self,path,value):
        path=tuple(path)
        value=float(value)
        if len(path)!=4 or not all(isinstance(p,str) and p for p in path) or not math.isfinite(value):
            raise ValueError("Invalid observation")
        n,m,s=self.leaves.get(path,(0,0.,0.))
        delta=value-m
        m+=delta/(n+1)
        self.leaves[path]=(n+1,m,s+delta*(value-m))
        self.n+=1

    def nll(self,variances):
        p,d,s,c,r=map(float,variances)
        if not all(math.isfinite(v) and v>=0 for v in (p,d,s,c,r)) or r<=0:
            raise ValueError("Invalid variance")
        if self.n<2:
            raise ValueError("Insufficient observations")
        center=sum(n*m for n,m,q in self.leaves.values())/self.n
        def update(t,v):
            a,b,q,ld=t
            den=1+v*a
            return np.array((a/den,b/den,q-v*b*b/den,ld+math.log1p(v*a)))
        level={key:update((n/r,n*(m-center)/r,(q+n*(m-center)**2)/r,n*math.log(r)),c)
               for key,(n,m,q) in self.leaves.items()}
        for v in (s,d,p):
            parent=defaultdict(lambda:np.zeros(4))
            for key,t in level.items():
                parent[key[:-1]]+=t
            level={key:update(t,v) for key,t in parent.items()}
        a,b,q,ld=sum(level.values())
        return .5*(ld+math.log(a)+q-b*b/a+(self.n-1)*math.log(2*math.pi))

    def fit(self,province=None):
        counts=[len({p[:i] for p in self.leaves}) for i in range(1,5)]
        if counts[0]<2 or any(a>=b for a,b in zip(counts,counts[1:]+[self.n])):
            raise ValueError("Insufficient nested replication")
        if province is not None and (not math.isfinite(province) or province<0):
            raise ValueError("Invalid fixed variance")
        def unpack(x):
            return x if province is None else np.r_[province,x]
        initial=np.array([4.,9.,16.,25.,36.])
        bounds=[(0,None)]*4+[(1e-9,None)]
        if province is not None:
            initial=initial[1:]; bounds=bounds[1:]
        fit=minimize(lambda x:self.nll(unpack(x)),initial,bounds=bounds,method="L-BFGS-B")
        v=unpack(fit.x)
        return dict(converged=bool(fit.success),n=self.n,variance_components=dict(zip(NAMES,map(float,v))),
                    restricted_log_likelihood=-float(fit.fun),boundary=bool(min(v[:-1])<1e-6),
                    population_claim_authorized=False)

    def profile(self,grid):
        return [dict(fixed_province_variance=float(p),**self.fit(float(p))) for p in grid]
