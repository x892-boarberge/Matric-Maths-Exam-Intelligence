"""Deterministic synthetic case matrix; never read operational files."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse

from src.tutor.historical_regression_export import create_historical_export
from src.tutor.regression_export import export_synthetic_records
from audit import audit_historical, audit_direct

ASSESSMENT="joint01"
CUTOFF="2026-02-01T00:00:00+00:00"
START="2025-01-01T00:00:00+00:00"
PRIOR="2026-01-01T00:00:00+00:00"
EARLIER="2025-12-01T00:00:00+00:00"
FUTURE="2026-03-01T00:00:00+00:00"
PATH=["p","d","s","c"]
NEW=["p","d","s","new"]
COLUMNS=("prior","practice")

def historical_case_matrix():
    assessments=[]; memberships=[]; predictors=[]; attestations=[]
    def assessment(learner,y=70,**kw):
        return dict(learner_id=learner,assessment_id=ASSESSMENT,origin="synthetic",
                    purpose="independent_reassessment",assisted=False,previously_exposed=False,
                    mathematically_verified=True,outcome=y,timestamp=CUTOFF,**kw)
    def member(learner,start=START,end=None,path=PATH):
        return dict(learner_id=learner,start=start,end=end,path=list(path))
    def attest(m,**kw):
        return dict(dict(m,origin="synthetic",source_id="synthetic_registry",available_at=EARLIER),**kw)
    def pred(learner,name,value,when=PRIOR,measured=None):
        return dict(learner_id=learner,origin="synthetic",name=name,value=value,
                    available_at=when,measured_at=measured or when,source_id="synthetic_predictor")
    cases=("complete","zero","joint","only_prior","outcome_missing","duplicate","ineligible",
           "transfer","expired","future_membership","overlap","no_membership","wrong_origin","late",
           "conflict","duplicate_att","latest_valid","future_only","latest_null","ambiguous_latest")
    for c in cases:
        a=assessment(c,0 if c=="zero" else None if c in ("joint","outcome_missing") else 70)
        if c=="ineligible":
            a["assisted"]=True
        assessments.append(a)
        if c=="duplicate":
            assessments.append(dict(a))
        if c not in ("joint","no_membership"):
            if c=="transfer":
                ms=[member(c,end=CUTOFF),member(c,start=CUTOFF,path=NEW)]
            elif c=="expired":
                ms=[member(c,end=PRIOR)]
            elif c=="future_membership":
                ms=[member(c,start=FUTURE)]
            elif c=="overlap":
                ms=[member(c),member(c,start=PRIOR,path=NEW)]
            else:
                ms=[member(c)]
            memberships.extend(ms)
            if c=="wrong_origin":
                attestations.append(attest(ms[0],origin="development"))
            elif c=="late":
                attestations.append(attest(ms[0],available_at=CUTOFF))
            elif c=="conflict":
                attestations.append(attest(member(c,path=NEW)))
            elif c=="duplicate_att":
                attestations.extend([attest(ms[0]),attest(ms[0],source_id="second_synthetic_registry")])
            else:
                attestations.extend(attest(m) for m in ms)
        if c!="joint":
            predictors.append(pred(c,"practice",0 if c=="zero" else 2))
        if c not in ("joint","only_prior"):
            if c=="future_only":
                predictors.append(pred(c,"prior",99,CUTOFF))
            elif c=="latest_null":
                predictors.extend([pred(c,"prior",10,EARLIER),pred(c,"prior",None)])
            elif c=="ambiguous_latest":
                predictors.extend([pred(c,"prior",10),pred(c,"prior",11)])
            elif c=="latest_valid":
                predictors.extend([pred(c,"prior",10,EARLIER),pred(c,"prior",11),
                                   pred(c,"prior",99,CUTOFF),pred(c,"prior",100,FUTURE)])
            else:
                predictors.append(pred(c,"prior",0 if c=="zero" else 10))
    return assessments,memberships,predictors,attestations

def direct_case_matrix():
    def record(c,y,p):
        return dict(learner_id=c,assessment_id=ASSESSMENT,origin="synthetic",
                    purpose="independent_reassessment",assisted=False,previously_exposed=False,
                    mathematically_verified=True,outcome=y,outcome_timestamp=CUTOFF,
                    path=PATH,predictors=p)
    def p(x):
        return dict(value=x,available_at=PRIOR,source_id="synthetic_predictor")
    rows=[record("complete",70,{"prior":p(10),"practice":p(2)}),
          record("zero",0,{"prior":p(0),"practice":p(0)}),
          record("joint",None,{}),
          record("outcome_missing",None,{"prior":p(10),"practice":p(2)}),
          record("duplicate",70,{"prior":p(10),"practice":p(2)}),
          record("duplicate",70,{"prior":p(10),"practice":p(2)}),
          record("ineligible",70,{"prior":p(10),"practice":p(2)})]
    rows[-1]["assisted"]=True
    return rows

def evidence():
    with TemporaryDirectory() as temp:
        base=Path(temp)
        a,m,p,att=historical_case_matrix()
        historical=base/"historical.db"
        direct=base/"direct.db"
        create_historical_export(historical,a,m,p)
        export_synthetic_records(direct,direct_case_matrix())
        before={k:sha256(k.read_bytes()).hexdigest() for k in (historical,direct)}
        h=audit_historical(historical,ASSESSMENT,COLUMNS,att)
        d=audit_direct(direct,ASSESSMENT,COLUMNS)
        after={k:sha256(k.read_bytes()).hexdigest() for k in (historical,direct)}
        assert before==after
        return dict(protocol="SIRV-03B-JOINT01",synthetic_only=True,
                    input_sha256={k.name:v for k,v in before.items()},inputs_unchanged=True,
                    historical=h,direct=d)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(evidence(),f,indent=2,allow_nan=False)
        f.write("\n")

if __name__=="__main__":
    main()
