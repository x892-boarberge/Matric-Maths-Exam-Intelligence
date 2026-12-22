"""Corpus-wide screening (not independent mathematical or release approval).

Uses the project's own examiner fingerprints and historical source prompts.
Large financial amounts and exam sums are not intrinsically errors. Compare
magnitude relative to the source item; require manual review of all flags.
"""
from collections import Counter,defaultdict
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
POOL=ROOT/"data/processed/tutor/variant_pools"
OUT=ROOT/"reports/critical-remediation/examiner_variant_inventory.json"
DECIMAL=re.compile(r"\d+\.\d{9,}")
NUM=re.compile(r"(?<![A-Za-z_])\d+(?:\.\d+)?")


def numbers(text):
    clean=re.sub(r"\b\d{4}_P[12]_Q[\w.]+", "", str(text or ""))
    clean=re.sub(r"(?<=\d) (?=\d{3}\b)","",clean)
    return [float(x) for x in NUM.findall(clean) if len(x)<25]


def build():
    from tutor.question_loader import load_year_questions,discover_papers
    from tutor.v7_teaching import exact_playbook
    sources={}
    for year,paper in discover_papers():
        try:
            sources.update({q.problem_id:q.prompt for q in load_year_questions(year,paper=paper)})
        except (ValueError,OSError):
            pass
    fp=json.loads((ROOT/"data/processed/fingerprint/diagram_fingerprint.json").read_text())
    diagram_parents={f"{x['year']}_{x['paper']}_Q{x['question_number']}" for x in fp["questions_with_figures"]}
    rows={};groups=defaultdict(dict);counts=Counter()
    manifest=json.loads((ROOT/"reports/critical-remediation/ten_variant_selection_manifest.json").read_text())["selections"]
    for path in sorted(POOL.glob("*_pool.json")):
        qid=path.stem.removesuffix("_pool")
        try:
            raw=json.loads(path.read_text(encoding="utf-8-sig"))
            items=raw.get("variants",[]) if isinstance(raw,dict) else raw
            if not isinstance(items,list):raise ValueError("not a list")
        except (OSError,ValueError,TypeError):
            counts["unreadable_pools"]+=1;continue
        counts["pools"]+=1;counts["variants"]+=len(items)
        entry=exact_playbook(qid)
        source=entry.get("question_text") or entry.get("official_prompt") or sources.get(qid)
        original=max(numbers(source),default=0)
        big=long=diagram_unverified=0; maximum=0
        parent=qid.split("_Q")[0]+"_Q"+qid.split("_Q")[-1].split(".")[0]
        on_diagram_parent=parent in diagram_parents
        for v in items:
            if not isinstance(v,dict):continue
            num=max(numbers(v.get("variant_question")),default=0);maximum=max(maximum,num)
            # Threshold is a triage signal, not a universal constraint.
            if original and num>=1000 and num>original*10:big+=1
            if DECIMAL.search(str(v.get("demonstration",""))):long+=1
            if on_diagram_parent and not any(v.get(k) for k in ("diagram_image","diagram_path","diagram_spec","diagram")):
                diagram_unverified+=1
            sid=v.get("variant_set_id")
            if sid:
                family=re.sub(r"_\d+$","",sid)
                groups[family].setdefault(qid,set()).add(sid)
        row={"count":len(items),"source_prompt_found":bool(source),"source_max":original,
             "variant_prompt_max":maximum,"magnitude_review":big,"long_decimal_working":long,
             "diagram_parent_unverified_variant_reference":diagram_unverified}
        rows[qid]=row
        for k in ("magnitude_review","long_decimal_working","diagram_parent_unverified_variant_reference"):counts[k]+=row[k];counts[k+"_pools"]+=bool(row[k])
        counts["source_prompt_missing_pools"]+=not bool(source)
    linked={}
    for name,qsets in groups.items():
        if len(qsets)<2:continue
        common=set.intersection(*qsets.values())
        staged=[set(manifest.get(q,{}).get("linked_set_ids",[])) for q in qsets]
        staged_common=set.intersection(*staged)
        linked[name]={"question_ids":sorted(qsets),"source_common_sets":len(common),"staged_common_sets":len(staged_common)}
    counts["linked_families"]=len(linked)
    counts["linked_families_fewer_than_ten_source_common"]=sum(v["source_common_sets"]<10 for v in linked.values())
    counts["linked_families_fewer_than_ten_staged_common"]=sum(v["staged_common_sets"]<10 for v in linked.values())
    return {"status":"screening_only","production_authorized":False,"counts":dict(counts),"pools":rows,"linked_families":linked}


if __name__=="__main__":
    report=build()
    OUT.write_text(json.dumps(report,ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report["counts"],indent=2))
