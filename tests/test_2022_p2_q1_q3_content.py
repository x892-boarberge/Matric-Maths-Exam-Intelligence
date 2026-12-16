from __future__ import annotations
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "data/processed/tutor/question_templates"
PLAYBOOKS = ROOT / "data/processed/tutor/playbooks"
OBJECTIVES = ROOT / "data/processed/tutor/teaching_objectives"
EXAM = ROOT / "data/raw/exams/2022_nov_p2_exam_maths.pdf"
MEMO = ROOT / "data/raw/memos/2022_nov_p2_memo_maths.pdf"
EXAM_SHA = "2AB6C4C7D1C8F202B20041BFCF46A1D5D390B8CA22D53EE80D75701EB851F000"
MEMO_SHA = "683ADC90ABBDAB1804B14FF1015819FA3A732B707663138FCFE6EDDEBCAB7549"
EXPECTED = {
 "Q1": ({"1.1.1","1.1.2","1.2","1.3","1.4","1.5.1","1.5.2"},12,[3],[3]),
 "Q2": ({"2.1","2.2","2.3","2.4","2.5"},8,[4],[4]),
 "Q3": ({"3.1.1","3.1.2","3.1.3","3.1.4","3.2","3.3.1","3.3.2"},20,[5],[5,6,7,8]),
}
def read(path):
 return json.loads(path.read_text(encoding="utf-8"))
def digest(path):
 return hashlib.sha256(path.read_bytes()).hexdigest().upper()

def test_source_coverage_marks_hashes_and_draft_only():
 assert digest(EXAM)==EXAM_SHA
 assert digest(MEMO)==MEMO_SHA
 for q,(numbers,total,exam_pages,memo_pages) in EXPECTED.items():
  template=read(TEMPLATES/f"template_2022_P2_{q}.json")
  play=read(PLAYBOOKS/f"2022_P2_{q}.json")
  by_n={x["n"]:x for x in template["subquestions"]}
  assert set(by_n)==numbers==set(play["subquestions"])
  assert sum(x["marks"] for x in by_n.values())==total
  assert sum(x["marks"] for x in play["subquestions"].values())==total
  assert play["question_marks_source_total"]==total
  for src in (template["source"],play["source"]):
   assert src["exam_sha256"]==EXAM_SHA
   assert src["memo_sha256"]==MEMO_SHA
   assert src["exam_printed_pages"]==exam_pages
   assert src["memo_printed_pages"]==memo_pages
  assert template["source"]["content_status"]=="draft_formative_only"
  assert play["content_status"]=="draft_formative_only"
  assert play["independent_review_status"]=="pending"
  assert "not been performed" in play["mathematical_verification"]
  for n,item in play["subquestions"].items():
   assert item["question_id"]==f"2022_P2_{q}.{n.split('.',1)[1]}"
   assert item["marks"]==by_n[n]["marks"]
   assert item["skill_id"]==by_n[n]["skill_id"]
   assert item["demonstration"] and item["official_memo_methods"] and item["memo_marks"]
   assert item["answer_only_full_marks"] is True
   for oid in item["teaching_objective_ids"]:
    obj=read(OBJECTIVES/f"{oid.removesuffix('_V1')}.json")
    assert obj["objective_id"]==oid
    assert obj["question_id"]==item["question_id"]
    assert obj["skill_id"]==item["skill_id"]
    assert obj["trigger_misconception"] is None
    assert obj["lesson"]["probe"]["expected"]
    assert obj["diagnostic_boundary"]

def test_independent_calculation_anchors_and_source_rounding_notes():
 votes=[9,22,10,21,11,15,20,12,19,16]
 x=[32,89,35,82,50,59,81,40,79,65]
 ybar=sum(votes)/10
 sd=math.sqrt(sum((v-ybar)**2 for v in votes)/10)
 assert sum(votes)==155 and ybar==15.5
 assert round(sd,2)==4.59
 assert sum(v>=ybar-sd for v in votes)==8
 xb=sum(x)/10
 sxx=sum((u-xb)**2 for u in x)
 sxy=sum((u-xb)*(v-ybar) for u,v in zip(x,votes))
 b=sxy/sxx; a=ybar-b*xb
 r=sxy/math.sqrt(sxx*sum((v-ybar)**2 for v in votes))
 assert math.isclose(a,1.7709753928,abs_tol=1e-8)
 assert math.isclose(b,0.2243304674,abs_tol=1e-8)
 assert math.isclose(r,0.9836962251,abs_tol=1e-8)
 assert round(a+b*72)==18
 assert round(2400*100/7,2)==34285.71
 assert Fraction(-4-2,6-4)==-3
 assert (Fraction(-2+6,2),Fraction(-3-4,2))==(2,Fraction(-7,2))
 assert Fraction(-8,6)==Fraction(-4,3)
 area=Fraction(1,2)*Fraction(23,5)*3-Fraction(1,2)*Fraction(8,5)*Fraction(4,3)
 assert area==Fraction(35,6)
 alpha=180+math.degrees(math.atan(-3))
 theta=math.degrees(math.atan(5/6))
 assert round(alpha,2)-round(theta,2)==68.62
 assert round(alpha-theta,2)==68.63
 q2=read(PLAYBOOKS/"2022_P2_Q2.json")
 assert "local slopes decrease" in q2["source_interpretation_notes"][1]
 assert "become steeper" in q2["source_interpretation_notes"][1]
 q2_template=read(TEMPLATES/"template_2022_P2_Q2.json")
 q2_5=next(row for row in q2_template["subquestions"] if row["n"]=="2.5")
 assert len(q2_5["steps"])==1 and q2_5["steps"][0]["mark"] is None
 assert "OR" in q2_5["expected_fn"] and "Do not require both" in q2_5["expected_fn"]
 assert "step scoring unresolved" in q2_5["steps"][0]["s"]
 assert "either" in q2["subquestions"]["2.5"]["expected"] and "Do not require both" in q2["subquestions"]["2.5"]["expected"]
 assert "Do not divide the two marks into one mark for each wording" in q2["subquestions"]["2.5"]["mark_resolution"]
 q3=read(PLAYBOOKS/"2022_P2_Q3.json")
 assert "source-inconsistent" in q3["source_interpretation_notes"][0]
 assert "68.62°" in q3["subquestions"]["3.3.1"]["expected"]
 assert "68.63°" in q3["source_interpretation_notes"][1]
 assert "35/6" in q3["subquestions"]["3.3.2"]["expected"]

def test_diagnostic_citations_are_bounded_and_conflicting_clause_excluded():
 lines={"1.1.1":1658,"1.1.2":1659,"1.2":1660,"1.3":1661,"1.4":1662,"1.5.1":1663,"1.5.2":1664,
        "2.1":1670,"2.2":1671,"2.3":1672,"2.4":1673,"2.5":1674,
        "3.1.1":1679,"3.1.2":1680,"3.1.4":1681,"3.2":1682,"3.3.1":1683,"3.3.2":1684}
 for q in EXPECTED:
  play=read(PLAYBOOKS/f"2022_P2_{q}.json")
  for n,item in play["subquestions"].items():
   diag=item["dbe_diagnostic"]
   oid=item["teaching_objective_ids"][0]
   obj=read(OBJECTIVES/f"{oid.removesuffix('_V1')}.json")
   assert obj["trigger_misconception"] is None
   if n in lines:
    assert diag["source_csv_line"]==lines[n]
    assert obj["dbe_source"]["source_csv_line"]==lines[n]
    assert "cohort-level" in diag["use_boundary"].lower()
   else:
    assert diag is None and obj["dbe_source"] is None
 q3=read(PLAYBOOKS/"2022_P2_Q3.json")["subquestions"]["3.2"]["dbe_diagnostic"]
 assert "C lies on CD" in q3["mapping_note"]
 assert q3["excluded_source_clause"]=="Some candidates substituted the coordinates of C instead of the coordinates of A."
 assert "C lies on CD" in q3["source_conflict_reason"]
 q24=read(PLAYBOOKS/"2022_P2_Q2.json")["subquestions"]["2.4"]["dbe_diagnostic"]
 assert q24["subquestion_ref"] is None
 assert "matches Q2.4" in q24["mapping_note"]
