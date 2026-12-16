"""Generate 30 linked 2024 P1 Q10 speed and distance variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL_DIR = ROOT / "data" / "processed" / "tutor" / "variant_pools"
SKILLS = {"10.1": "calculus.optimisation.max", "10.2": "calculus.optimisation.model"}


def _step(index: int, desc: str, marks: int, forms: list[str], group: str = "A", final: bool = False) -> dict:
    return {"index": index, "desc": desc, "marks": marks, "forms": forms, "method_group": group, "is_final": final, "match_mode": "keyword"}


def _item(sub: str, index: int, set_id: str, question: str, answer: str, demo: str,
          alternative: list[str], scheme: list[dict], params: dict,
          misconception_id: str, misconception: list[str]) -> dict:
    return {
        "variant_id": f"2024_P1_Q{sub}_SET_{index:02d}",
        "variant_set_id": set_id,
        "source_year": 2024,
        "source_paper": "P1",
        "source_question_id": "2024_P1_Q10",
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
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q10",
        }],
        "parameters": {**params, "variant_set_id": set_id},
        "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
    }


def build_pools() -> dict[str, list[dict]]:
    pools = {sub: [] for sub in SKILLS}
    durations = (4, 6, 8, 10, 12, 14)
    for index in range(30):
        case = index + 1
        a = 3 * (index // len(durations) + 1)
        duration = durations[index % len(durations)]
        b = a * duration
        turning_time = duration // 2
        maximum_speed = a * duration * duration // 4
        distance = a * duration**3 // 6
        assert a * duration * duration % 4 == 0 and a * duration**3 % 6 == 0
        set_id = f"2024_P1_Q10_LINKED_{case:02d}"
        common = {
            "quadratic_speed_coefficient": a,
            "linear_speed_coefficient": b,
            "duration_hours": duration,
            "maximum_speed_time": turning_time,
            "maximum_speed": maximum_speed,
            "distance": distance,
        }
        speed_text = f"s'(t)=-{a}t^2+{b}t"
        q101 = f"A cyclist's speed is {speed_text} km/h. Find the maximum speed during the ride."
        answer101 = str(maximum_speed)
        d101 = f"Differentiate speed: -{2*a}t+{b}=0.\nt={turning_time} h.\ns'({turning_time})={maximum_speed} km/h."
        s101 = [
            _step(1, "Differentiate speed and set to zero", 1, [f"-{2*a}t+{b}=0", f"t={turning_time}"]),
            _step(2, "Find stationary time", 1, [f"t={turning_time}"]),
            _step(3, "Substitute into the speed function", 1, [f"s'({turning_time})={maximum_speed}", f"maximum speed={maximum_speed}"], final=True),
            _step(1, "Use the vertex formula for the speed quadratic", 1, [f"t=-{b}/(-{2*a})={turning_time}"], group="B"),
            _step(2, "Evaluate the vertex height", 2, [f"s'({turning_time})={maximum_speed}", f"maximum speed={maximum_speed}"], group="B", final=True),
        ]
        pools["10.1"].append(_item(
            "10.1", case, set_id, q101, answer101, d101,
            [f"t=-{b}/(-{2*a})={turning_time}", f"s'({turning_time})={maximum_speed}"], s101, common,
            "M_2024_P1_Q10_MAX_SPEED_STOP_TIME",
            [f"s'(t)=0 gives t=0 or t={duration}", f"maximum occurs at t={duration}"],
        ))

        q102 = f"A cyclist's speed is {speed_text} km/h. The ride begins at t=0 with s(0)=0 and ends at the later zero of the speed function. Find the distance travelled."
        answer102 = str(distance)
        distance_cubic_coefficient = -(a // 3)
        distance_square_coefficient = b // 2
        antiderivative = f"s(t)={distance_cubic_coefficient}t^3+{distance_square_coefficient}t^2+C"
        cubic_distance_term = distance_cubic_coefficient * duration**3
        square_distance_term = distance_square_coefficient * duration**2
        substitution = f"s({duration})={cubic_distance_term}+{square_distance_term}"
        d102 = (
            f"Factor speed: -{a}t(t-{duration})=0.\nt=0 or t={duration}; use the later time.\n"
            f"Integrate: {antiderivative}.\nThe coefficients are {distance_cubic_coefficient} and {distance_square_coefficient}.\n"
            f"{substitution}.\ns(0)=0 gives C=0.\ns({duration})={distance} km."
        )
        s102 = [
            _step(1, "Factor speed to find departure and stop times", 1, [f"-{a}t(t-{duration})=0"]),
            _step(2, "Select the later time", 1, [f"t=0 or t={duration}"]),
            _step(3, "Integrate speed and identify coefficients", 1, [f"a={distance_cubic_coefficient}; b={distance_square_coefficient}", antiderivative]),
            _step(4, "Substitute the stopping time", 1, [substitution]),
            _step(5, "Use the initial distance and evaluate", 1, [f"s(0)=0 gives C=0; s({duration})={distance}", f"s({duration})={distance}"], final=True),
            _step(1, "Recognize the quadratic area relation", 1, [f"vmax={maximum_speed}; duration={duration}", f"maximum speed={maximum_speed}"], group="B"),
            _step(2, "Use the exact area ratio", 1, [f"distance=(2/3)*{duration}*{maximum_speed}", f"distance=2/3*{duration}*{maximum_speed}"], group="B"),
            _step(3, "Evaluate the distance", 3, [f"distance={distance}", f"s({duration})={distance}"], group="B", final=True),
        ]
        pools["10.2"].append(_item(
            "10.2", case, set_id, q102, answer102, d102,
            [f"vmax={maximum_speed}; duration={duration}", f"distance=(2/3)*{duration}*{maximum_speed}", f"distance={distance}"], s102, common,
            "M_2024_P1_Q10_MAX_SPEED_AS_DISTANCE",
            [f"maximum speed={maximum_speed} km/h", f"distance=maximum speed*{duration}={maximum_speed*duration}"],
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
                "year": 2024, "paper": "P1", "question_id": "2024_P1_Q10", "subquestion": sub,
                "exam_document": "data/raw/exams/2024_nov_p1_exam_maths.pdf",
                "marking_source": "data/processed/memo_step_marks/memo_step_marks_2024_P1.csv",
                "pool_authoring_note": "Thirty linked quadratic-speed variants; generated method alternatives are explicitly mathematical and not labelled as official memo quotations.",
            },
            "variant_authoring_provenance": "synthetic_question_faithful_parameter_variation",
            "variants": variants,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({sub: len(items) for sub, items in pools.items()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
