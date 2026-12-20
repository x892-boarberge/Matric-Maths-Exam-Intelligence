import copy
import numpy as np
import pytest
from mm_ie_evidence import adjudicate,summarize,STAGES
from mm_ie_study import episode,assessment,generate,one_trial,observation_mask,summarize_trials,AS_OF,when

def e(learner="1",strategy="A",outcomes=(True,True,True)):
    return episode(learner,"synthetic_class",strategy,outcomes)
def one(row,as_of=AS_OF):
    return adjudicate([row],as_of)[0]
def event(row,stage):
    return next(x for x in row["assessments"] if x["stage"]==stage)

def test_clean_independent_transfer_retention_and_assisted_retry():
    r=one(e())
    assert (r["immediate"],r["transfer"],r["retention"],r["joint"])==("success",)*4
    a=e(); a["assessments"]=[event(a,"immediate")]
    r=one(a);assert r["immediate"]=="success" and r["transfer"]==r["retention"]=="missing"
    assert r["joint"]=="unknown"

@pytest.mark.parametrize("change,expected",[
    ({"assisted":True},"assisted"),
    ({"previously_exposed":True},"exposure_unverified"),
    ({"prior_exposure_verified":False},"exposure_unverified"),
    ({"mathematically_verified":False},"unverified_measurement"),
    ({"target_opportunity":False},"unverified_measurement"),
    ({"target_present":None},"unknown_measurement"),
    ({"target_present":True},"failure"),
    ({"learner_id":"other"},"identity_mismatch"),
    ({"skill":"other"},"identity_mismatch"),
    ({"family":"synthetic_family_base"},"not_structural_transfer"),
    ({"timestamp":when(8)},"outside_window"),
])
def test_transfer_fail_closed(change,expected):
    row=e(); event(row,"transfer").update(change)
    assert one(row)["transfer"]==expected

def test_same_content_different_id_and_teaching_example_rejected():
    row=e(); a=event(row,"transfer");a["fingerprint"]=row["baseline"]["fingerprint"]
    assert a["item_id"]!=row["baseline"]["item_id"]
    assert one(row)["transfer"]=="repeated_item"
    row=e();a=event(row,"transfer");a["fingerprint"]=row["delivery"]["examples"][0]["fingerprint"]
    assert one(row)["transfer"]=="repeated_item"
    row=e();event(row,"retention")["fingerprint"]=event(row,"transfer")["fingerprint"]
    assert one(row)["retention"]=="repeated_item"

def test_retention_window_and_pending_not_failure():
    row=e();event(row,"retention")["timestamp"]=when(30)
    assert one(row)["retention"]=="success"
    event(row,"retention")["timestamp"]=when(38)
    assert one(row)["retention"]=="outside_window"
    row=e();event(row,"transfer")["passed"]=False
    r=one(row,when(10))
    assert r["transfer"]=="failure" and r["retention"]=="pending" and r["joint"]=="pending"

def test_ambiguous_not_best_of_retries_and_no_retroactive_success():
    row=e();a=copy.deepcopy(event(row,"transfer"));a["attempt_id"]="second";row["assessments"].append(a)
    assert one(row)["transfer"]=="ambiguous_stage"
    row=e();row["assessments"]=[a for a in row["assessments"] if a["stage"]!="transfer"]
    r=one(row);assert r["retention"]=="success" and r["joint"]=="unknown"

def test_delivery_status_retains_allocated_arm():
    a=e("1","A");a["delivery"]=None
    b=e("2","B");b["delivery"]["strategy"]="A"
    c=e("3","A");c["delivery"]["version"]="other_version"
    d=e("4","B");d["delivery"]["delivery_verified"]=False
    rs=adjudicate([a,b,c,d],AS_OF)
    assert [r["delivery"] for r in rs]==["not_delivered","crossover","version_deviation","unverified_delivery"]
    assert rs[0]["transfer"]==rs[1]["transfer"]=="success"
    assert rs[3]["transfer"]=="delivery_exposure_unverified"
    s=summarize(rs);assert s["endpoints"]["retention"]["A"]["assigned"]==2
    assert s["endpoints"]["retention"]["B"]["assigned"]==2

def test_duplicate_episodes_attempts_and_delivery_fail_closed():
    a=e("1","A");b=e("2","B")
    with pytest.raises(ValueError,match="unique randomized"):
        adjudicate([a,copy.deepcopy(a)],AS_OF)
    b["baseline"]["attempt_id"]=a["baseline"]["attempt_id"]
    with pytest.raises(ValueError,match="attempt reused"):
        adjudicate([a,b],AS_OF)
    b=e("2","B");b["delivery"]["delivery_id"]=a["delivery"]["delivery_id"]
    with pytest.raises(ValueError,match="delivery reused"):
        adjudicate([a,b],AS_OF)

def test_baseline_and_origin_ineligible_fail_closed():
    row=e();row["baseline"]["timestamp"]=when(3)
    with pytest.raises(ValueError,match="baseline/assignment"):
        one(row)
    row=e();event(row,"transfer")["origin"]="development"
    with pytest.raises(ValueError,match="synthetic-only"):
        one(row)
    row=e();row["baseline"]["prior_exposure_verified"]=False
    with pytest.raises(ValueError,match="baseline/assignment"):
        one(row)

def test_exact_difference_bounds_empty_measurement_and_negative_control():
    A=e("1","A"); B=e("2","B")
    s=summarize(adjudicate([A,B],AS_OF))
    assert s["endpoints"]["retention"]["observed_difference_B_minus_A"]==0
    assert s["endpoints"]["retention"]["assigned_difference_missingness_bounds"]==[0,0]
    B["assessments"]=[]
    s=summarize(adjudicate([A,B],AS_OF))
    assert s["endpoints"]["retention"]["observed_difference_B_minus_A"] is None
    assert s["endpoints"]["retention"]["assigned_difference_missingness_bounds"]==[-1,0]
    assert s["endpoints"]["retention"]["B"]["unknown"]==1
    assert not s["real_causal_effect_authorized"]

def test_paired_simulation_balance_truth_and_denominators():
    a=generate(2026133001);b=generate(2026133001)
    for x,y in zip(a[1:],b[1:]): np.testing.assert_array_equal(x,y)
    assigned=a[2];assert sum(assigned)==120
    assert all(sum(assigned[i:i+20])==10 for i in range(0,240,20))
    data=one_trial(2026133001)
    for stage in STAGES:
        ref=data["complete"]["complete_assigned_difference"][stage]
        x=data["complete"]["summary"]["endpoints"][stage]
        assert x["observed_difference_B_minus_A"]==pytest.approx(ref)
        assert x["A"]["measured"]==x["B"]["measured"]==120
        for k,row in data.items():
            x=row["summary"]["endpoints"][stage]
            lo,hi=x["assigned_difference_missingness_bounds"]
            assert lo-1e-12<=ref<=hi+1e-12
            assert x["A"]["measured"]+x["A"]["unknown"]==120
            assert x["B"]["measured"]+x["B"]["unknown"]==120
    s=summarize_trials([data["MNAR"]]);assert s["retention"]["complete_assigned_difference_inside"]==1
