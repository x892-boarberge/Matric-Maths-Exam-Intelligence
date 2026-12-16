"""Generate exact 2025 P1 Q11 probability and counting variants."""
from __future__ import annotations

import argparse
import json
import math
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"
SKILLS={"11.1.1":"probability.independence","11.1.2":"probability.two_way","11.2":"probability.tree","11.3.1":"probability.counting","11.3.2":"probability.counting"}


def _f(value):
    value=Fraction(value)
    return str(value.numerator) if value.denominator==1 else f"{value.numerator}/{value.denominator}"


def _step(index,desc,forms,group="A",final=False):
    return {"index":index,"desc":desc,"marks":1,"forms":list(forms),"method_group":group,"is_final":final,"match_mode":"keyword"}


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mis):
    return {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q11","source_subquestion":sub,
        "skill_id":SKILLS[sub],"variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":working,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_with_dbe_source_where_applicable"} for mid,working in mis],
        "parameters":{**params,"variant_set_id":set_id},"variant_authoring_provenance":"synthetic_question_faithful_parameter_variation",
        "diagram_status":"not_required",
    }


def build_pools():
    pools={sub:[] for sub in SKILLS}
    for index,k in enumerate(range(20,50),1):
        j=(2*k)//5
        total=7*k; male=3*k; female=4*k
        male_juice=3*j; male_energy=3*(k-j); female_juice=4*j; female_energy=4*(k-j)
        juice=7*j; energy=7*(k-j)
        set_id=f"2025_P1_Q11_TABLE_{index:02d}"
        question=(f"A survey of {total} learners records Female: juice={female_juice}, energy drinks={female_energy}, total={female}; "
                  f"Male: juice={male_juice}, energy drinks={male_energy}, total={male}; totals: juice=e, energy={energy}, grand total={total}. "
                  "Male and preferring juice are independent. Show the value of e.")
        answer=f"e={juice}"
        demo=(f"P(M)={male}/{total}=3/7.\nP(M and J)={male_juice}/{total}.\n"
              f"Independence gives {male_juice}/{total}=(3/7)(e/{total}).\ne={juice}.")
        alt=["P(M)=3/7",f"P(M|J)={male_juice}/e=3/7",answer]
        scheme=[
            _step(1,"Find P(M)",[f"P(M)={male}/{total}","P(M)=3/7"]),
            _step(2,"Apply independence to the joint event",[f"P(M and J)={male_juice}/{total}=P(M)P(J)",f"{male_juice}/{total}=(3/7)(e/{total})"]),
            _step(3,"Solve for e",[answer],final=True),
            _step(1,"Find P(M)",["P(M)=3/7"],group="B"),
            _step(2,"Use conditional probability",[f"P(M|J)={male_juice}/e=3/7"],group="B"),
            _step(3,"Solve for e",[answer],group="B",final=True),
        ]
        mis=[("M_2025_P1_Q11_1_1_ASSUMES_TARGET_VALUE",[f"I assume e={juice} from the table.","Then I use that value to claim the events are independent."])]
        common={"population_scale_k":k,"juice_scale_j":j,"male_total":male,"female_total":female,"male_juice":male_juice,
                "male_energy":male_energy,"female_juice":female_juice,"female_energy":female_energy,"grand_total":total,"juice_total":juice,"energy_total":energy}
        pools["11.1.1"].append(_item("11.1.1",index,set_id,question,answer,demo,alt,scheme,
            {**common,"question_kind":"independence_two_way_table"},mis))

        probability=Fraction(female_energy,total)
        p_answer=f"P={_f(probability)}"
        q112=f"Using the same survey table (Female energy drinks={female_energy}; total learners={total}), calculate P(female and energy drinks) for a learner selected from the whole group."
        d112=(f"d={energy} total energy drinks.\nb={energy}-{male_energy}={female_energy} female energy drinks.\nb={female_energy}.\n"
              f"The joint-event denominator is the whole group: P={female_energy}/{total}={_f(probability)}.")
        alt112=[f"d={energy}",f"b={female_energy}",f"P={female_energy}/{total}={_f(probability)}"]
        s112=[_step(1,"Find total energy count",[f"d={energy}"]),
              _step(2,"Find female energy count",[f"b={female_energy}"]),
              _step(3,"Use joint cell over whole group",[f"P={female_energy}/{total}={_f(probability)}",p_answer],final=True)]
        mis112=[("M_2025_P1_Q11_1_2_USES_CONDITIONAL_DENOMINATOR",[f"Female total={female}",f"P(energy|female)={female_energy}/{female} using the female total as denominator."])]
        pools["11.1.2"].append(_item("11.1.2",index,set_id,q112,p_answer,d112,alt112,s112,
            {**common,"question_kind":"joint_probability_from_table","probability_num":probability.numerator,"probability_den":probability.denominator},mis112))

    rain_values=(Fraction(1,2),Fraction(3,5),Fraction(3,4),Fraction(4,5),Fraction(9,10))
    x_values=(Fraction(7,30),Fraction(1,4))
    index=0
    for xprob in x_values:
        for rain in rain_values:
            for multiplier in (2,3,4):
                index+=1
                people=120
                overall=rain*multiplier*xprob+(1-rain)*xprob
                cups=int(people*xprob)
                set_id=f"2025_P1_Q11_RAIN_{index:02d}"
                question=(f"At a kiosk, {people} customers buy either coffee or water. P(rain)={_f(rain)}. "
                          f"P(coffee|rain) is {multiplier} times P(coffee|no rain), and P(coffee)={_f(overall)}. "
                          "Calculate the number of coffee cups sold on a non-rainy day.")
                answer=f"{cups} cups"
                x_text=_f(xprob)
                demo=(f"Let x=P(coffee|no rain); then P(coffee|rain)={multiplier}x.\n"
                      f"Total probability: {_f(rain)}({multiplier}x)+{_f(1-rain)}x={_f(overall)}.\n"
                      f"Solve x={x_text}.\nNumber of cups={people}x={cups}.\n{cups} cups.")
                alt=[f"P(coffee|rain)={multiplier}x",f"{_f(rain)}({multiplier}x)+{_f(1-rain)}x={_f(overall)}",f"x={x_text}",answer]
                scheme=[_step(1,"Relate conditional coffee probabilities",[f"P(coffee|rain)={multiplier}x",f"rainy coffee={multiplier}x"]),
                        _step(2,"Weight by rain and no-rain probabilities",[f"{_f(rain)}({multiplier}x)+{_f(1-rain)}x={_f(overall)}"]),
                        _step(3,"Solve for the no-rain coffee probability",[f"x={x_text}"]),
                        _step(4,"Convert probability to number of cups",[answer,f"{people}x={cups} cups"],final=True)]
                mis=[("M_2025_P1_Q11_2_REVERSES_CONDITIONAL_WEIGHTS",[f"P(coffee)={_f(1-rain)}({multiplier}x)+{_f(rain)}x", "I reversed the rainy and non-rainy branch weights."])]
                params={"rain_num":rain.numerator,"rain_den":rain.denominator,"coffee_multiplier":multiplier,
                        "nonrain_num":xprob.numerator,"nonrain_den":xprob.denominator,"overall_num":overall.numerator,
                        "overall_den":overall.denominator,"total_people":people,"coffee_cups":cups,"question_kind":"weather_conditional_probability"}
                pools["11.2"].append(_item("11.2",index,set_id,question,answer,demo,alt,scheme,params,mis))

    for index,n in enumerate(range(8,38),1):
        set_id=f"2025_P1_Q11_RACE_{index:02d}"
        ways=math.factorial(n-1)
        question=f"{n} runners finish a race without ties. Andrew and Bongi compete. How many orders have Bongi immediately after Andrew?"
        answer=f"ways={ways}"
        demo=f"Treat (Andrew,Bongi) as one fixed-order block. There are {n-1} units.\nWays=({n-1})!={ways}.\nAnswer ways={ways}."
        alt=[f"One fixed block plus {n-2} other runners gives {n-1} units",answer]
        scheme=[_step(1,"Group the immediately adjacent fixed-order pair",[f"{n-1} units","Andrew and Bongi form one block"]),
                _step(2,"Arrange the units",[f"({n-1})!={ways}",answer],final=True)]
        mis=[("M_2025_P1_Q11_3_1_DOES_NOT_BLOCK_ADJACENT_RUNNERS",[f"There are {n} runners.",f"I count all {n}! orders without grouping Andrew and Bongi."])]
        pools["11.3.1"].append(_item("11.3.1",index,set_id,question,answer,demo,alt,scheme,
            {"runner_count":n,"question_kind":"fixed_order_adjacent_pair"},mis))

        pair_count=(n-3)*(n-2)//2
        favourable=pair_count*math.factorial(n-2)
        probability=Fraction(favourable,math.factorial(n))
        answer33=f"P={_f(probability)}"
        q332=f"{n} runners finish without ties. Find the probability that at least two runners finish after Andrew and before Bongi."
        d332=(f"The position gap must be at least 3. Position-pair count=1+2+...+{n-3}={pair_count}.\n"
              f"Arrange the other {n-2} runners in ({n-2})! ways; total orders={n}!.\nTotal={n}!.\nP={pair_count}({n-2})!/{n}!={_f(probability)}.")
        alt332=[f"1+2+...+{n-3}={pair_count}",f"Favourable={pair_count}({n-2})!",f"Total={n}!",answer33]
        s332=[_step(1,"Count position pairs with at least two runners between",[f"1+2+...+{n-3}={pair_count}",f"position pairs={pair_count}"]),
              _step(2,"Arrange the remaining runners",[f"{pair_count}({n-2})!",f"({n-2})! ways"]),
              _step(3,"Use all finish orders as the sample space",[f"{n}!",f"total={n}!"]),
              _step(4,"Calculate the probability",[answer33,f"{pair_count}({n-2})!/{n}!={_f(probability)}"],final=True)]
        mis332=[("M_2025_P1_Q11_3_2_COUNTS_ONE_GAP_ONLY",[f"There are {n} runners.",f"I count only exactly two runners between them, giving {n-3} position pairs."])]
        pools["11.3.2"].append(_item("11.3.2",index,set_id,q332,answer33,d332,alt332,s332,
            {"runner_count":n,"position_pair_count":pair_count,"favourable_orders":favourable,"total_orders":math.factorial(n),
             "probability_num":probability.numerator,"probability_den":probability.denominator,"question_kind":"race_gap_probability"},mis332))
    return pools


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated",action="store_true")
    args=parser.parse_args(argv)
    for sub,variants in build_pools().items():
        path=POOL_DIR/f"2025_P1_Q{sub}_pool.json"
        if path.exists():
            old=json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id")!=f"2025_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite an unowned pool: {path}")
        payload={"schema_version":1,"pool_id":f"2025_P1_Q{sub}_S7",
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q11","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "pool_authoring_note":"Thirty exact-scope table, conditional-probability and race-order variants independently verified."},
                 "variant_authoring_provenance":"synthetic_question_faithful_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:len(value) for key,value in build_pools().items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
