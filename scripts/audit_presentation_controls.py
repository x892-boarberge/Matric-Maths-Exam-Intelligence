"""Correct final-form controls over linked historical and authorized variants.

This checks only submitted memo text, not unobserved handwriting, diagrams,
learner reasoning, or every possible correct method.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
os.environ["MATRICMATH_LLM_OFF"]="1"
os.environ["USE_LLM_FALLBACK"]="false"
from tutor import founder_preview
from tutor.presentation_assessment import assess_presentation, SUPPORTED_RULES, catalogue

def audit():
    total=Counter()
    flags=[]
    for paper in ("2024_P1","2024_P2","2025_P1","2025_P2"):
        for row in founder_preview.questions(paper):
            anchor=founder_preview.historical_anchor(row["question_id"])
            if not anchor:
                continue
            total["historical_memos"]+=1
            cases=[(anchor.problem_id,anchor.prompt,anchor.expected_answer)]
            _,items=founder_preview.selected_variants(anchor)
            total["authorized_variant_memos"]+=len(items)
            cases.extend((v["variant_id"],v["variant_question"],v.get("expected_answer") or v.get("expected")) for v in items)
            for item,prompt,memo in cases:
                if not memo:
                    total["missing_memo"]+=1
                    continue
                outcome=assess_presentation(anchor.skill_id,prompt,memo,str(memo).splitlines())
                for r in outcome["assessments"]:
                    if r["status"]=="triggered":
                        flags.append({"item":item,"rule":r["rule_id"],"evidence":r["evidence"]})
    return {"catalogue":len(catalogue()),"explicit_predicates":len(SUPPORTED_RULES),
            "missing_predicates":len(catalogue())-len(SUPPORTED_RULES),"counts":dict(total),
            "memo_flags":flags,"scope":"memo-as-submission controls; not full worked solutions"}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    r=audit()
    args.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="memo_flags"}),len(r["memo_flags"]), "flags")
    raise SystemExit(bool(r["memo_flags"]))
