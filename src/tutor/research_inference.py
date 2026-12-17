"""Research inference; model assumptions never imply publication approval."""
import numpy as np
from scipy.stats import t
from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
from scipy.sparse import csr_matrix

def binary_variance_model(paths,outcomes):
    y=np.asarray(outcomes,float)
    if y.ndim!=1 or len(y)!=len(paths) or not np.isin(y,[0,1]).all() or len(set(y))!=2:
        raise ValueError("Both binary outcomes required")
    ids={}; rows=[]; cols=[]; ident=[]
    for i,p in enumerate(paths):
        if len(p)!=4: raise ValueError("Four levels required")
        for d in range(1,5):
            key=tuple(p[:d])
            if key not in ids:
                ids[key]=len(ident); ident.append(d-1)
            rows.append(i);cols.append(ids[key])
    if min(ident.count(d) for d in range(4))<2:
        raise ValueError("Replicated levels required")
    z=csr_matrix((np.ones(len(rows)),(rows,cols)),shape=(len(y),len(ids)))
    model=BinomialBayesMixedGLM(y,np.ones((len(y),1)),z,np.array(ident),vcp_p=.5)
    fit=model.fit_vb()
    ok=bool(fit.optim_retvals.success)
    return dict(status="variational_bayes" if ok else "not_converged",
        variances=dict(zip(("province","district","school","classroom"),np.exp(2*fit.vcp_mean).tolist())) if ok else None,
        log_sd_posterior_sd=fit.vcp_sd.tolist() if ok else None,
        population_claim_authorized=False)

def controlled_change(records):
    """Cluster-level difference in changes, one arm per independent cluster.
    Requires complete paired outcomes; no causal authorization.
    """
    clusters={}
    for cluster,arm,baseline,followup in records:
        if type(arm) is not bool or not np.isfinite([baseline,followup]).all():
            raise ValueError("Complete finite pairs and boolean arm required")
        a,values=clusters.setdefault(cluster,(arm,[]))
        if a!=arm: raise ValueError("Mixed cluster assignment")
        values.append(followup-baseline)
    groups=[np.array([np.mean(v) for a,v in clusters.values() if a==arm]) for arm in (False,True)]
    if min(map(len,groups))<2: raise ValueError("Replicated clusters per arm required")
    a,b=groups
    va=a.var(ddof=1)/len(a);vb=b.var(ddof=1)/len(b)
    effect=float(b.mean()-a.mean())
    se=np.sqrt(va+vb)
    df=(va+vb)**2/(va**2/(len(a)-1)+vb**2/(len(b)-1)) if se else None
    margin=float(t.ppf(.975,df)*se) if df else None
    return dict(contrast=effect,interval=[effect-margin,effect+margin] if margin is not None else None,
        estimand="equal_cluster_weighted_difference_in_changes",causal_effect_authorized=False,
        population_claim_authorized=False)

def bootstrap_variances(model, *, replicates=199, seed=42):
    """Parametric bootstrap from fitted nested Gaussian model.
    Percentile intervals are exploratory, especially at boundaries.
    """
    from .national_research import NationalREML,NAMES
    if replicates<20: raise ValueError("At least 20 replicates required")
    fit=model.fit()
    if not fit["converged"]: return dict(status="initial_fit_failed",intervals=None)
    rng=np.random.default_rng(seed)
    v=fit["variance_components"]; draws=[]; failures=0
    for _ in range(replicates):
        effects={}; simulated=NationalREML()
        for path,(n,_,__) in model.leaves.items():
            mean=0.
            for d,name in enumerate(NAMES[:-1],1):
                key=path[:d]
                if key not in effects: effects[key]=rng.normal(0,np.sqrt(v[name]))
                mean+=effects[key]
            r=v["residual"]
            simulated.leaves[path]=(n,mean+rng.normal(0,np.sqrt(r/n)),(r*rng.chisquare(n-1) if n>1 else 0.0))
            simulated.n+=n
        trial=simulated.fit()
        if trial["converged"]: draws.append([trial["variance_components"][k] for k in NAMES])
        else: failures+=1
    intervals=dict(zip(NAMES,np.quantile(draws,[.025,.975],axis=0).T.tolist())) if len(draws)>=.9*replicates else None
    return dict(status="exploratory_bootstrap",intervals=intervals,failures=failures,replicates=replicates,
                population_claim_authorized=False)
