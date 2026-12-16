"""Generate exact 2025 P1 Q7 future-value and loan-repayment variants."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP, localcontext
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POOL_DIR=ROOT/"data"/"processed"/"tutor"/"variant_pools"


def _money(value):
    return Decimal(value).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)


def _fixed_decimal(value, places=12):
    quantum = Decimal(1).scaleb(-places)
    return format(Decimal(value).quantize(quantum, rounding=ROUND_HALF_UP), "f")


def _trim_decimal(value):
    return value.rstrip("0").rstrip(".") if "." in value else value


def _rate_text(rate_bps):
    return str(Decimal(rate_bps)/Decimal(100))


def _step(index,desc,forms,group="A",final=False):
    return {"index":index,"desc":desc,"marks":1,"forms":list(forms),"method_group":group,"is_final":final,"match_mode":"keyword"}


def _item(sub,index,set_id,question,answer,demo,alternative,scheme,params,mis_examples,official_route_working=None):
    item = {
        "variant_id":f"2025_P1_Q{sub}_SET_{index:02d}","variant_set_id":set_id,
        "source_year":2025,"source_paper":"P1","source_question_id":"2025_P1_Q7","source_subquestion":sub,
        "skill_id":{"7.2":"finance.annuity.future","7.3.1":"finance.loan.n","7.3.2":"finance.loan.final"}[sub],
        "variant_question":question,"expected_answer":answer,"expected":answer,
        "demonstration":demo,"alternative_working":alternative,"step_scheme":scheme,
        "misconception_examples":[{"working":work,"expected_misconception_id":mid,"authoring_provenance":"educator_authored_from_dbe_diagnostic_2025_P1_Q7"} for mid,work in mis_examples],
        "parameters":{**params,"linked_set_id":set_id},"variant_authoring_provenance":"synthetic_date_and_parameter_faithful_finance_variation",
        "diagram_status":"not_required",
    }
    if official_route_working is not None:
        item["official_route_working"] = official_route_working
    return item


def _loan_state(principal,annual_bps,payment,missed=3):
    with localcontext() as ctx:
        ctx.prec=50
        i=Decimal(annual_bps)/Decimal(10000)/Decimal(12)
        balance_raw=Decimal(principal)*(1+i)**missed
        balance_for_log=_money(balance_raw)
        ratio_display=Decimal(1)-balance_for_log*i/Decimal(payment)
        ratio_full=Decimal(1)-balance_raw*i/Decimal(payment)
        if not (Decimal(0)<ratio_display<Decimal(1)) or not (Decimal(0)<ratio_full<Decimal(1)):
            raise ValueError("monthly payment must exceed monthly interest")
        n_cont_display=-(ratio_display.ln())/((Decimal(1)+i).ln())
        n_cont_full=-(ratio_full.ln())/((Decimal(1)+i).ln())
        payment_count=int(n_cont_display.to_integral_value(rounding=ROUND_CEILING))
        full_precision_payment_count=int(n_cont_full.to_integral_value(rounding=ROUND_CEILING))
        if payment_count != full_precision_payment_count:
            raise ValueError("display rounding changes the payment count; independent review is required")
        full_before_final=payment_count-1
        balance_after=(balance_raw*(1+i)**full_before_final-Decimal(payment)*(((1+i)**full_before_final-1)/i))
        final=_money(balance_after*(1+i))
        return i,balance_raw,balance_for_log,n_cont_display,n_cont_full,payment_count,full_before_final,balance_after,final


def build_pools():
    pools={"7.2":[],"7.3.1":[],"7.3.2":[]}
    index=0
    for amount in (1500,1800,2000,2300,2600):
        for annual_bps in (480,500,540,580,620,660):
            index+=1
            with localcontext() as ctx:
                ctx.prec=50
                i=Decimal(annual_bps)/Decimal(10000)/Decimal(4)
                periods=24
                future=Decimal(amount)*sum((1+i)**power for power in range(1,periods+1))
                answer=_money(future)
            rate_percent=_rate_text(annual_bps)
            annual_rate_decimal=str(Decimal(annual_bps)/Decimal(10000))
            set_id=f"2025_P1_Q7_SAVINGS_{index:02d}"
            question=(f"A saver deposits R{amount} at the beginning of each quarter from 1 January 2020 through 1 October 2025, "
                      f"making 24 deposits. The account pays {rate_percent}% p.a. compounded quarterly. Find the accumulated amount on 1 January 2026.")
            i_text=str(i)
            answer_text=f"F=R{answer}"
            ordinary24=f"F_ordinary={amount}[((1+{i_text})^24-1)/{i_text}]"
            route_a=[
                f"i={annual_rate_decimal}/4={i_text}",
                f"n=24; {ordinary24}",
                "F=F_ordinary(1+i); last deposit earns one more quarter",
                answer_text,
            ]
            ordinary25=f"F_ordinary={amount}[((1+{i_text})^25-1)/{i_text}]"
            route_b=[
                f"i={annual_rate_decimal}/4={i_text}",
                f"n=25; {ordinary25}",
                f"F=F_ordinary-{amount}",
                answer_text,
            ]
            demo="\n".join(route_a)
            scheme=[
                _step(1,"Find the quarterly rate",[f"i={annual_rate_decimal}/4",f"i={i_text}"]),
                _step(2,"Use the 24-quarter ordinary future-value formula",[route_a[1],ordinary24]),
                _step(3,"Apply the beginning-of-quarter adjustment",[route_a[2],"multiply by (1+i)"]),
                _step(4,"State the accumulated amount",[answer_text,f"{answer}"],final=True),
                _step(1,"Find the quarterly rate",[f"i={annual_rate_decimal}/4",f"i={i_text}"],group="B"),
                _step(2,"Use the 25-quarter ordinary annuity",[route_b[1]],group="B"),
                _step(3,"Subtract the initial deposit to convert to an annuity due",[route_b[2]],group="B"),
                _step(4,"State the accumulated amount",[answer_text,f"{answer}"],group="B",final=True),
            ]
            mis=[
                ("M_2025_P1_Q7_2_WRONG_DEPOSIT_COUNT",[f"There are 24 deposits at quarterly dates.","I counted n=23 deposits.",f"Use n=23 in the annuity formula."]),
                ("M_2025_P1_Q7_2_OMITS_FINAL_QUARTER",[f"F={amount}[((1+i)^24-1)/i].","This ordinary annuity omits the extra quarter after the last beginning-of-quarter deposit."]),
                ("M_2025_P1_Q7_2_USES_PRESENT_VALUE",[f"P={amount}[1-(1+i)^-24]/i.","I used present value for the accumulated future balance."]),
            ]
            pools["7.2"].append(_item("7.2",index,set_id,question,answer_text,demo,route_b,scheme,
                {"deposit_amount":amount,"annual_rate_bps":annual_bps,"deposit_count":periods,"quarterly_rate":str(i),"expected_future_cents":int(answer*100),"question_kind":"quarterly_annuity_due"},mis,
                official_route_working={"A":route_a,"B":route_b}))

    index=0
    for principal in (700000,800000,900000,1000000,1100000):
        for annual_bps in (580,620,650,680,710,740):
            index+=1
            payment=10000
            missed=3
            i,balance_raw,balance_for_log,n_cont_display,n_cont_full,payments,full_before_final,balance_after,final=_loan_state(principal,annual_bps,payment,missed)
            total_months=missed+payments
            annual_percent=_rate_text(annual_bps)
            n_text=f"{n_cont_display:.3f}"
            rounded_balance=_money(balance_raw)
            set_id=f"2025_P1_Q7_LOAN_{index:02d}"
            dates=f"28 February 2024; first payment after three missed months; monthly repayments begin 30 June 2024"
            q731=(f"A loan of R{principal} is granted on {dates} at {annual_percent}% p.a. compounded monthly. "
                  f"The monthly repayment is R{payment}. How many completed months from the loan date are needed to settle it?")
            answer731=f"{total_months} months"
            i_text=str(i)
            pv_formula=f"{rounded_balance}=10000[1-(1+{i_text})^(-n)]/{i_text}"
            demo731=(f"i={annual_percent}/12={i_text}.\nBalance after 3 missed months={principal}(1+i)^3=R{rounded_balance}.\n"
                     f"Present value of repayments: {pv_formula}.\nTaking logarithms gives n={n_text}.\nRound up to {payments} full payments.\n"
                     f"Total from loan date=3+{payments}={total_months} months.")
            scheme731=[
                _step(1,"Grow the balance through the three missed months",[f"Balance after 3 missed months={principal}(1+i)^3",f"R{rounded_balance}"]),
                _step(2,"Use present value of monthly repayments",[pv_formula,"PV annuity formula"]),
                _step(3,"Use logarithms to solve for n",[f"n={n_text}",f"n={n_cont_display:.2f}" ]),
                _step(4,"Round up to full monthly payments",[f"{payments} full payments",f"n={payments}" ]),
                _step(5,"Add missed months to total elapsed time",[answer731,f"3+{payments}={total_months} months"],final=True),
            ]
            alt731=[f"Balance after 3 missed months={principal}(1+i)^3",pv_formula,f"n={n_text}",f"{payments} full payments",f"Total=3+{payments}={total_months} months",answer731]
            mis731=[
                ("M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS",[f"The loan is R{principal} and the first 3 payments are missed.","I use the original principal at the first repayment date; no interest is added for the missed months."]),
                ("M_2025_P1_Q7_3_1_USES_FUTURE_VALUE",[f"F=10000[((1+i)^n-1)/i].","I used a future value formula to solve the loan repayment period."]),
                ("M_2025_P1_Q7_3_1_OMITS_MISSED_MONTHS_FROM_TOTAL",[f"n={n_text} payment months.",f"Total=ceil(n)={payments} months only; I did not add the 3 missed months."]),
            ]
            params={"principal":principal,"annual_rate_bps":annual_bps,"payment":payment,"missed_months":missed,
                    "monthly_rate":str(i),"balance_after_missed_cents":int(rounded_balance*100),"continuous_n":str(n_cont_display),
                    "continuous_n_from_unrounded_balance":str(n_cont_full),
                    "full_payments":payments,"total_months":total_months,"full_payments_before_final":full_before_final,
                    "final_balance_cents":int(_money(balance_after)*100),"final_payment_cents":int(final*100),"question_kind":"loan_with_missed_initial_payments"}
            pools["7.3.1"].append(_item("7.3.1",index,set_id,q731,answer731,demo731,alt731,scheme731,params,mis731))

            q732=(f"For the same loan at {annual_percent}% p.a. compounded monthly with repayments of R{payment}, "
                  f"there are {full_before_final} regular payments before the final payment. Calculate the final payment one month after those payments.")
            answer732=f"R{final}"
            balance_text=_fixed_decimal(balance_after,12)
            n_full_text=_trim_decimal(_fixed_decimal(n_cont_full,12))
            fractional_text=_trim_decimal(_fixed_decimal(n_cont_full-Decimal(full_before_final),12))
            a_formula=f"A={principal}(1+{i_text})^{missed+full_before_final}"
            f_formula=f"F={payment}[((1+{i_text})^{full_before_final}-1)/{i_text}]"
            balance_formula=f"Balance=A-F=R{balance_text}"
            final_formula=f"Final payment=R{balance_text}(1+{i_text})=R{final}"
            route_a=[a_formula,f_formula,balance_formula,final_formula]
            route_b=[
                f"n={n_full_text}; remaining n-{full_before_final}={fractional_text} after {full_before_final} regular payments",
                f"P={payment}[1-(1+{i_text})^(-{fractional_text})]/{i_text}=R{balance_text}",
                f"Balance=P=R{balance_text}",
                final_formula,
            ]
            scheme732=[
                _step(1,"Accumulate the loan balance through missed and regular-payment periods",[route_a[0]],group="A"),
                _step(2,"Accumulate the regular repayments to the same date",[route_a[1]],group="A"),
                _step(3,"Subtract to find the full-precision residual balance",[route_a[2]],group="A"),
                _step(4,"Add one month of interest and round only the final payment to cents",[route_a[3],answer732],group="A",final=True),
                _step(1,"Find the full-precision fractional repayment period",[route_b[0]],group="B"),
                _step(2,"Use present value for the fractional remaining period",[route_b[1]],group="B"),
                _step(3,"State the full-precision residual balance",[route_b[2]],group="B"),
                _step(4,"Add one month of interest and round only the final payment to cents",[route_b[3],answer732],group="B",final=True),
            ]
            demo732="\n".join(route_b)
            mis732=[
                ("M_2025_P1_Q7_3_2_WRONG_BALANCE_PERIODS",[f"Use n={total_months} months in the outstanding balance formula.",f"This includes missed months as if they were payments; final n={full_before_final} regular payments is different."]),
                ("M_2025_P1_Q7_3_2_OMITS_FINAL_MONTH_INTEREST",[f"Outstanding balance before final payment is R{balance_text}.","Final payment equals the balance; no extra month interest is applied."]),
            ]
            params732={**params,"question_kind":"loan_final_payment_after_extra_month",
                       "balance_before_final_cents":int(_money(balance_after)*100),
                       "balance_before_final_unrounded":balance_text}
            pools["7.3.2"].append(_item("7.3.2",index,set_id,q732,answer732,demo732,route_a,scheme732,params732,mis732,
                official_route_working={"A":route_a,"B":route_b}))
    return pools


def _selected_active_variants(sub, variants):
    """Apply a reviewed selection manifest before writing an active pool.

    Q7.2 retains ten source-authored variants in its active pool. The full
    thirty-item candidate source remains available to tests and recovery.
    Refuse regeneration if the checked-in selection manifest is missing or
    inconsistent, so a routine refresh cannot silently restore surplus IDs.
    """
    if sub != "7.2":
        return variants
    manifest_path = POOL_DIR / "2025_P1_Q7.2_selection_manifest.json"
    if not manifest_path.is_file():
        raise ValueError("the reviewed Q7.2 ten-variant selection manifest is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    selected_ids = manifest.get("selected_variant_ids")
    active_count = manifest.get("active_count")
    if (
        not isinstance(selected_ids, list)
        or len(selected_ids) != 10
        or len(set(selected_ids)) != 10
        or active_count != 10
        or manifest.get("question_id") != "2025_P1_Q7.2"
    ):
        raise ValueError("the reviewed Q7.2 selection manifest is invalid")
    by_id = {item.get("variant_id"): item for item in variants}
    if any(variant_id not in by_id for variant_id in selected_ids):
        raise ValueError("the Q7.2 manifest names an unavailable generated variant")
    return [by_id[variant_id] for variant_id in selected_ids]


def _pool_authoring_note(sub, active_count):
    if sub == "7.2":
        return (
            "Ten active exact-provenance finance variants selected from the independently "
            "checked 30-item set; both official annuity-due methods are retained."
        )
    return (
        f"{active_count} source-linked finance variants; intermediate loan calculations "
        "retain full precision and the final currency answer is rounded to cents."
    )


def _update_q72_selection_manifest_hash(pool_path, manifest_path=None):
    manifest_path = manifest_path or (POOL_DIR / "2025_P1_Q7.2_selection_manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["active_pool_sha256"] = hashlib.sha256(pool_path.read_bytes()).hexdigest().upper()
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated",action="store_true")
    parser.add_argument("--subquestion",choices=("7.2","7.3.1","7.3.2"),help="limit a refresh to one pool")
    args=parser.parse_args(argv)
    pools=build_pools()
    if args.subquestion:
        pools={args.subquestion:pools[args.subquestion]}
    for sub,variants in pools.items():
        path=POOL_DIR/f"2025_P1_Q{sub}_pool.json"
        if path.exists():
            old=json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id")!=f"2025_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite an unowned pool: {path}")
            if sub == "7.2":
                manifest_path = POOL_DIR / "2025_P1_Q7.2_selection_manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                current_hash = hashlib.sha256(path.read_bytes()).hexdigest().upper()
                if current_hash != manifest.get("active_pool_sha256"):
                    raise SystemExit("Refusing to refresh Q7.2: active pool hash differs from its selection manifest")
        variants = _selected_active_variants(sub, variants)
        payload={"schema_version":1,"pool_id":f"2025_P1_Q{sub}_S7",
                 "source":{"year":2025,"paper":"P1","question_id":"2025_P1_Q7","subquestion":sub,
                           "exam_document":"data/raw/exams/2025_nov_p1_exam_maths.pdf",
                           "marking_source":"data/raw/memos/2025_nov_p1_memo_maths.pdf",
                           "exam_sha256":"48f257790ca4400cb9fab5bbaaf9955deeb1dff268f72da80e8e339cd8e95684",
                           "memo_sha256":"3ce14ca7f0866f4033906d5a569ff9e039859f020c69a5adfbc66d5b18110e39",
                           "pool_authoring_note":_pool_authoring_note(sub,len(variants))},
                 "variant_authoring_provenance":"synthetic_question_faithful_finance_parameter_variation","variants":variants}
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        if sub == "7.2":
            _update_q72_selection_manifest_hash(path)
    print(json.dumps({key:len(value) for key,value in pools.items()},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
