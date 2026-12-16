"""Generate 30 linked 2024 P1 Q11 three-set probability variants."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {"11.1": "probability.venn", "11.2": "probability.set", "11.3": "probability.independence"}


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _fraction(numerator: int, denominator: int) -> str:
    factor = math.gcd(numerator, denominator)
    return f"{numerator // factor}/{denominator // factor}"


def _item(sub: str, index: int, set_id: str, question: str, answer: str, demo: str,
          alternative: list[str], scheme: list[dict], params: dict,
          misconception_id: str, misconception: list[str]) -> dict:
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q11",
        "source_subquestion": sub,
        "skill_id": SKILLS[sub],
        "variant_question": question,
        "expected_answer": answer,
        "expected": answer,
        "demonstration": demo,
        "alternative_working": alternative,
        "step_scheme": scheme,
        "misconception_examples": [{
            "working": misconception,
            "expected_misconception_id": misconception_id,
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q11",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "diagram_status": "required" if sub == "11.1" else "shared_venn_context_required",
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    for index in range(30):
        case = index + 1
        triple = 1 + index % 4
        mt_only = 2 + index % 5
        # The supported Q11.1 example places MT-only in the centre. Keep the
        # generated observed error different from the true triple value.
        if triple == mt_only:
            triple = triple % 4 + 1
        mg_only = 1 + (index * 3) % 6
        tg_only = 2 + (index * 2) % 5
        t_only = 4 + (index * 5) % 8
        m_only = 8 + (index * 7) % 13
        g_only = 6 + (index * 4) % 11
        regions = {
            "m_only": m_only, "t_only": t_only, "g_only": g_only,
            "mt_only": mt_only, "mg_only": mg_only, "tg_only": tg_only,
            "triple": triple,
        }
        m_total = m_only + mt_only + mg_only + triple
        t_total = t_only + mt_only + tg_only + triple
        g_total = g_only + mg_only + tg_only + triple
        total = sum(regions.values())
        at_least_two = mt_only + mg_only + tg_only + triple
        intersection_mt = mt_only + triple
        # Keep the generated decision non-independent so the comparison task
        # has a stable expected conclusion across every linked set.
        if intersection_mt * total == m_total * t_total:
            g_only += 1
            regions["g_only"] = g_only
            g_total += 1
            total += 1
        assert m_total == m_only + mt_only + mg_only + triple
        assert t_total == t_only + mt_only + tg_only + triple
        assert g_total == g_only + mg_only + tg_only + triple
        assert intersection_mt * total != m_total * t_total
        set_id = f"2024_P1_Q11_LINKED_{case:02d}"
        params = {
            **regions, "m_total": m_total, "t_total": t_total,
            "g_total": g_total, "population": total,
            "at_least_two": at_least_two,
            "intersection_mt": intersection_mt,
            "probability_at_least_two": _fraction(at_least_two, total),
        }
        stem = (
            "All learners sit at least one of Mathematics (M), Tourism (T) and Geography (G). "
            f"Totals M={m_total}, T={t_total}, G={g_total}. "
            f"MT but not G={mt_only}; MG but not T={mg_only}; TG but not M={tg_only}; only T={t_only}."
        )
        map_answer = (
            f"M only={m_only}; T only={t_only}; G only={g_only}; "
            f"MT only={mt_only}; MG only={mg_only}; TG only={tg_only}; MTG={triple}"
        )
        q111 = f"{stem} Draw a Venn diagram representing all learners."
        d111 = (
            f"Tourism total: {t_only}+{mt_only}+{tg_only}+x={t_total}, so MTG={triple}.\n"
            f"M only={m_total}-{mt_only}-{mg_only}-{triple}={m_only}.\n"
            f"G only={g_total}-{mg_only}-{tg_only}-{triple}={g_only}.\n{map_answer}."
        )
        scheme111 = [
            _step(1, "Find and place the triple intersection", 1, [f"MTG={triple}"]),
            _step(2, "Place the three pair-only regions", 1, [f"MT only={mt_only}; MG only={mg_only}; TG only={tg_only}"]),
            _step(3, "Place the single-subject regions", 1, [f"M only={m_only}; T only={t_only}; G only={g_only}"], final=True),
        ]
        pools["11.1"].append(_item(
            "11.1", case, set_id, q111, map_answer, d111,
            [f"MTG={triple}", f"MT only={mt_only}; MG only={mg_only}; TG only={tg_only}", f"M only={m_only}; T only={t_only}; G only={g_only}"],
            scheme111, params, "M_2024_P1_Q11_PAIR_ONLY_AS_TRIPLE",
            [f"MT only={mt_only}", f"MTG={mt_only}"],
        ))

        probability = _fraction(at_least_two, total)
        q112 = f"{stem} Find the probability that a randomly chosen learner sits at least two subjects."
        d112 = f"At least two includes the three pair-only regions and the centre.\nFavourable={mt_only}+{mg_only}+{tg_only}+{triple}={at_least_two}.\nP={at_least_two}/{total}={probability}."
        scheme112 = [
            _step(1, "Count all intersection regions once", 1, [f"favourable={at_least_two}", f"favorable={at_least_two}", f"{mt_only}+{mg_only}+{tg_only}+{triple}={at_least_two}"]),
            _step(2, "Divide by the population", 1, [f"{at_least_two}/{total}={probability}", f"P={probability}"], final=True),
        ]
        pools["11.2"].append(_item(
            "11.2", case, set_id, q112, probability, d112,
            [f"favourable={at_least_two}; total={total}", f"P={at_least_two}/{total}={probability}"],
            scheme112, params, "M_2024_P1_Q11_OMIT_TRIPLE_FOR_AT_LEAST_TWO",
            [f"favourable={at_least_two-triple} from pair-only regions", f"P={at_least_two-triple}/{total}"],
        ))

        product = _fraction(m_total * t_total, total * total)
        intersection = _fraction(intersection_mt, total)
        q113 = f"{stem} Determine whether M and T are independent, showing the necessary calculations."
        d113 = (
            f"P(M)P(T)=({m_total}/{total})({t_total}/{total})={product}.\n"
            f"P(M and T)=({mt_only}+{triple})/{total}={intersection}.\n"
            f"{product} not equal {intersection}.\nM and T are not independent."
        )
        scheme113 = [
            _step(1, "Multiply the marginal probabilities", 1, [f"({m_total}/{total})({t_total}/{total})={product}", f"P(M)P(T)={product}"]),
            _step(2, "Find the full intersection", 1, [f"({mt_only}+{triple})/{total}={intersection}", f"P(M and T)={intersection}"]),
            _step(3, "Compare the probabilities", 1, [f"{product}!={intersection}", f"{product} not equal {intersection}", f"{product} is not equal to {intersection}"]),
            _step(4, "State the conclusion", 1, ["not independent"], final=True),
        ]
        pools["11.3"].append(_item(
            "11.3", case, set_id, q113, "not independent", d113,
            [f"P(M)P(T)={product}", f"P(M and T)={intersection}", f"{product} not equal {intersection}", f"The events are not independent"],
            scheme113, params, "M_2024_P1_Q11_PAIR_ONLY_FOR_INTERSECTION",
            [f"P(M and T)={mt_only}/{total}", f"I used only MT-only={mt_only}"],
        ))
    return pools


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-generated", action="store_true")
    args = parser.parse_args(argv)
    pools = build_pools()
    for sub, variants in pools.items():
        path = POOL_DIR / f"2024_P1_Q{sub}_pool.json"
        if path.exists():
            old = json.loads(path.read_text(encoding="utf-8"))
            if not args.refresh_generated or old.get("pool_id") != f"2024_P1_Q{sub}_S7":
                raise SystemExit(f"Refusing to overwrite a pool not owned by this generator: {path}")
        payload = {
            "schema_version": 1,
            "pool_id": f"2024_P1_Q{sub}_S7",
            "source": {
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q11", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty linked set-count variants with disjoint-region parameters and explicit educator-authored partial credit.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(items) for sub, items in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
