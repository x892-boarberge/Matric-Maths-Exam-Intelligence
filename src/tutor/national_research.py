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

    def _compiled_objective(self):
        """Vectorized sufficient statistics and exact forward derivatives."""
        keys=list(self.leaves)
        n,m,q=np.asarray([self.leaves[k] for k in keys],float).T
        center=np.dot(n,m)/self.n
        b=n*(m-center)
        q=q+n*(m-center)**2
        parents=[]
        for depth in (3,2,1):
            lookup={}
            ids=np.array([lookup.setdefault(k[:depth],len(lookup)) for k in keys])
            parents.append((ids,len(lookup)))
            keys=list(lookup)
        def objective(v):
            r=v[4]
            t=np.column_stack((n/r,b/r,q/r,n*np.log(r)))
            g=np.zeros((len(n),4,5))
            g[:,:3,4]=-t[:,:3]/r
            g[:,3,4]=n/r
            for j in (3,2,1,0):
                a,h,s,l=t.T
                da,dh,ds,dl=g.transpose(1,0,2)
                den=1+v[j]*a
                dv=np.eye(5)[j]
                dd=v[j]*da+a[:,None]*dv
                inv=1/den
                di=-dd*inv[:,None]**2
                t=np.column_stack((a*inv,h*inv,s-v[j]*h*h*inv,l+np.log1p(v[j]*a)))
                g=np.stack((da*inv[:,None]+a[:,None]*di,
                    dh*inv[:,None]+h[:,None]*di,
                    ds-(h*h*inv)[:,None]*dv-2*v[j]*(h*inv)[:,None]*dh-v[j]*(h*h)[:,None]*di,
                    dl+dd*inv[:,None]),axis=1)
                if j:
                    ids,size=parents[3-j]
                    nt=np.zeros((size,4)); ng=np.zeros((size,4,5))
                    np.add.at(nt,ids,t); np.add.at(ng,ids,g)
                    t,g=nt,ng
            a,h,s,l=t.sum(axis=0)
            da,dh,ds,dl=g.sum(axis=0)
            value=.5*(l+np.log(a)+s-h*h/a+(self.n-1)*np.log(2*np.pi))
            grad=.5*(dl+da/a+ds-2*h*dh/a+h*h*da/a**2)
            return float(value),grad
        return objective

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
        objective=self._compiled_objective()
        def value_gradient(x):
            value,grad=objective(unpack(x))
            return value,grad if province is None else grad[1:]
        fit=minimize(value_gradient,initial,jac=True,bounds=bounds,method="L-BFGS-B")
        v=unpack(fit.x)
        return dict(converged=bool(fit.success),n=self.n,variance_components=dict(zip(NAMES,map(float,v))),
                    restricted_log_likelihood=-float(fit.fun),boundary=bool(min(v[:-1])<1e-6),
                    population_claim_authorized=False)

    def profile(self,grid):
        return [dict(fixed_province_variance=float(p),**self.fit(float(p))) for p in grid]
