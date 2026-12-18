"""Streaming Gaussian REML with fixed covariates and nested random intercepts."""
import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

class HierarchicalREML:
    def __init__(self, columns, *, province_effect="fixed"):
        self.columns = tuple(columns)
        if not self.columns or len(set(self.columns)) != len(self.columns):
            raise ValueError("Unique predictor names required")
        if province_effect not in ("fixed", "random"):
            raise ValueError("Invalid province effect")
        self.province_effect = province_effect
        self.leaves = {}
        self.n = 0

    def add(self, path, predictors, outcome):
        path = tuple(path)
        x = np.asarray(predictors, dtype=float)
        if len(path) != 4 or any(not isinstance(k,str) or not k for k in path):
            raise ValueError("Complete institutional path required")
        if x.shape != (len(self.columns),) or not np.isfinite(x).all() or not np.isfinite(outcome):
            raise ValueError("Finite aligned observation required")
        z = np.r_[1., x, float(outcome)]
        if path not in self.leaves:
            self.leaves[path] = [0, np.zeros((len(z),len(z))), np.zeros(len(z))]
        cell = self.leaves[path]
        with np.errstate(over="raise", invalid="raise"):
            cross = cell[1] + np.outer(z,z)
            sums = cell[2] + z
        cell[0] += 1
        cell[1] = cross
        cell[2] = sums
        self.n += 1

    def _design(self):
        provinces = sorted({p[0] for p in self.leaves})
        fixed = self.province_effect == "fixed"
        names = ["intercept", *self.columns]
        if fixed:
            names += ["province:" + p for p in provinces[1:]]
        if len(set(names)) != len(names):
            raise ValueError("Conflicting design names")
        k = len(names)
        cells = {}
        for path,(n,cross,sums) in self.leaves.items():
            transform = np.zeros((len(sums), k+1))
            transform[:-1,:len(sums)-1] = np.eye(len(sums)-1)
            transform[-1,-1] = 1
            if fixed and path[0] != provinces[0]:
                transform[0,len(sums)-1+provinces.index(path[0])-1] = 1
            cells[path] = (n,transform.T@cross@transform,transform.T@sums)
        return names,cells

    def _evaluate(self, variances, cells, k):
        r = variances[-1]
        level = {p:(cross/r,sums/r,n/r,n*np.log(r)) for p,(n,cross,sums) in cells.items()}
        for v in reversed(variances[:-1]):
            parents = {}
            for path,(cross,sums,a,ld) in level.items():
                den = 1+v*a
                updated = (cross-v*np.outer(sums,sums)/den,sums/den,a/den,ld+np.log1p(v*a))
                key = path[:-1]
                if key in parents:
                    updated = tuple(a+b for a,b in zip(parents[key],updated))
                parents[key] = updated
            level = parents
        cross,_,_,ld = tuple(sum(t[i] for t in level.values()) for i in range(4))
        info = cross[:k,:k]
        rhs = cross[:k,k]
        chol = np.linalg.cholesky(info)
        beta = np.linalg.solve(info,rhs)
        q = cross[k,k]-rhs@beta
        value = .5*(ld+2*np.log(np.diag(chol)).sum()+q+(self.n-k)*np.log(2*np.pi))
        return value,beta,info

    def fit(self):
        names,cells = self._design()
        k = len(names)
        counts = [len({p[:d] for p in cells}) for d in range(1,5)]
        if not cells or self.n <= k or counts[0]<2 or any(a>=b for a,b in zip(counts,counts[1:]+[self.n])):
            raise ValueError("Insufficient nested replication")
        cross = sum(c[1] for c in cells.values())
        # Center and scale the design before optimization; transform inference back.
        means = cross[0,1:k]/self.n
        variances = cross.diagonal()[1:k]/self.n-means**2
        if not np.isfinite(variances).all() or np.any(variances <= 0):
            raise ValueError("Rank deficient design")
        transform = np.eye(k+1)
        transform[0,1:k] = -means/np.sqrt(variances)
        transform[1:k,1:k] = np.diag(1/np.sqrt(variances))
        cells = {p:(n,transform.T@c@transform,transform.T@s) for p,(n,c,s) in cells.items()}
        cross = sum(c[1] for c in cells.values())
        if np.linalg.matrix_rank(cross[:k,:k]) != k:
            raise ValueError("Rank deficient design")
        condition = float(np.linalg.cond(cross[:k,:k]))
        if not np.isfinite(condition) or condition > 1e10:
            raise ValueError("Ill-conditioned scaled design")
        scale = max(float((cross[-1,-1]-cross[0,-1]**2/self.n)/self.n),1e-6)
        labels = ["district","school","classroom","residual"]
        if self.province_effect == "random":
            labels.insert(0,"province")
        def objective(v):
            try:
                value = self._evaluate(v*scale,cells,k)[0]
                return value if np.isfinite(value) else np.inf
            except np.linalg.LinAlgError:
                return np.inf
        fits = [minimize(objective,np.full(len(labels),f),method="L-BFGS-B",
                         bounds=[(0,None)]*(len(labels)-1)+[(1e-9,None)])
                for f in (.1,.5)]
        valid = [f for f in fits if f.success and np.isfinite(f.fun)]
        base = dict(population_claim_authorized=False,causal_effect_authorized=False,
                    n=self.n,province_effect=self.province_effect,design_condition=condition)
        if not valid:
            return dict(base,status="not_converged")
        fit = min(valid,key=lambda f:f.fun)
        value,beta,info = self._evaluate(fit.x*scale,cells,k)
        back = transform[:k,:k]
        beta = back@beta
        covariance = back@np.linalg.solve(info,back.T)
        se = np.sqrt(np.diag(covariance))
        if not np.isfinite(beta).all() or not np.isfinite(se).all():
            return dict(base,status="invalid_inference")
        value -= np.linalg.slogdet(back)[1]
        z = norm.ppf(.975)
        return dict(base,status="conditional_reml_fit",restricted_log_likelihood=-float(value),
                    variance_components=dict(zip(labels,map(float,fit.x*scale))),
                    boundary=bool(min(fit.x[:-1])<1e-6),
                    coefficients={name:dict(estimate=float(b),standard_error=float(s),
                    interval95=[float(b-z*s),float(b+z*s)]) for name,b,s in zip(names,beta,se)},
                    uncertainty="plug_in_asymptotic_normal_conditional_on_fitted_variances")
