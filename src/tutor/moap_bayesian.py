"""Optional Bayesian reference analysis on synthetic evidence."""
def fit_nested_reference(records, *, draws=1000, tune=1000, seed=42):
    import bambi as bmb
    import arviz as az
    from .analytics_projection import SCHEMA
    data = SCHEMA.validate(records,lazy=True).copy()
    levels = ["province","district","school","classroom"]
    for i,level in reversed(list(enumerate(levels))):
        data[level] = data[levels[:i+1]].apply(lambda row: repr(tuple(row)),axis=1)
    model = bmb.Model("mark ~ 1 + (1|province) + (1|district) + (1|school) + (1|classroom)",data)
    result = model.fit(draws=draws,tune=tune,chains=4,cores=1,random_seed=seed)
    return result, az.summary(result), {"divergences":int(result.sample_stats.diverging.sum()),"population_claim_authorized":False}
