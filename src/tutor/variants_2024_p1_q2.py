"""Question-shaped practice variants authored for November 2024 P1 Q2."""
from __future__ import annotations

import random


QUESTION_ID = "2024_P1_Q2"
SKILLS = {
    "2.1.1": "sequences.ap.sum",
    "2.1.2": "sequences.ap.sum",
    "2.2.1": "sequences.quadratic.difference",
    "2.2.2": "sequences.quadratic.general",
}


def _step(index, desc, forms, *, group="A", final=False, mode="keyword"):
    return {
        "index": index,
        "desc": desc,
        "marks": 1,
        "forms": list(forms),
        "match_mode": mode,
        "is_final": final,
        "method_group": group,
    }


def _signed_n_term(value):
    if value == 0:
        return ""
    return (" + " if value > 0 else " - ") + f"{abs(value)}n"


def _signed_constant(value):
    if value == 0:
        return ""
    return (" + " if value > 0 else " - ") + str(abs(value))


def _base(item, subquestion, question, expected, demonstration, marks, steps,
          fatal_error, fast_path, hack, trap, presentation, grader_answer=None,
          parameters=None, alternative_working=None):
    subquestion_suffix = (
        subquestion[1:] if subquestion.startswith("2.") else "." + subquestion
    )
    source_subquestion_id = f"{QUESTION_ID}{subquestion_suffix}"
    params = dict(parameters or {})
    misconception_examples = []
    if subquestion == "2.1.1":
        n, a, d = int(params["n"]), int(params["a"]), int(params["d"])
        last = a + (n-1)*d
        misconception_examples = [{
            "working": [f"T_{n}={last}", f"The answer is T_{n}={last}"],
            "expected_misconception_id": "M_SEQ_TERM_VS_SUM",
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q2",
        }]
    elif subquestion == "2.1.2":
        a, d = int(params["a"]), int(params["d"])
        m, final = int(params["original_terms"]), int(params["extended_terms"])
        added = int(params["added_terms"])
        intercept = a-d
        added_sum = int(params["extended_sum"])-int(params["original_sum"])
        wrong_shift = f"sum from k=1 to {added} ({d}k{intercept:+d})={added_sum}"
        misconception_examples = [
            {"working": [f"T_{final}={params['extended_sum']}", f"T_{m}={params['original_sum']}", f"T_{final}-T_{m}={added_sum}"], "expected_misconception_id": "M_SEQ_TERM_VS_SUM", "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q2"},
            {"working": ["Use shifted sigma with k=1", wrong_shift], "expected_misconception_id": "M_2024_P1_Q2_SIGMA_SHIFT", "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q2"},
            {"working": [f"added terms={final}-{m}-1={added-1}", f"The number added is {added-1}"], "expected_misconception_id": "M_SEQ_SIGMA_COUNT", "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q2"},
        ]
    elif subquestion == "2.2.1":
        n = int(params["term_index"])
        wrong_difference = 2*n-1
        misconception_examples = [{
            "working": [f"D_{n}=2({n})-1={wrong_difference}", f"T_{n-1}=T_{n}-{wrong_difference}"],
            "expected_misconception_id": "M_2024_P1_Q2_FIRST_DIFFERENCE_INDEX",
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q2",
        }]
    elif subquestion == "2.2.2":
        misconception_examples = [{
            "working": ["Second difference=2; 2a=2", "a=2"],
            "expected_misconception_id": "M_SEQ_QUAD_SECOND_DIFF",
            "authoring_provenance": "educator_authored_hypothesis_for_2024_P1_Q2",
        }]
    return {
        "variant_id": f"{source_subquestion_id}:{item:02d}",
        "source_question_id": QUESTION_ID,
        "source_year": 2024,
        "source_paper": "P1",
        "source_subquestion": subquestion,
        "parameters": params,
        "skill_id": SKILLS[subquestion],
        "shape_id": source_subquestion_id,
        "variant_question": question,
        "problem": question,
        "expected": expected,
        "expected_answer": grader_answer or expected,
        "demonstration": demonstration,
        "alternative_working": list(alternative_working or []),
        "memo_marks": marks,
        "step_scheme": steps,
        "misconception_examples": misconception_examples,
        "fast_path": fast_path,
        "fatal_error": "Educator-authored check: " + fatal_error,
        "hack": hack,
        "trap": trap,
        "presentation": presentation,
        "answer_book_layout": demonstration.splitlines(),
        "diagram_status": "not_required",
    }


def gen_2_1_1(count=30, seed=20241124):
    rng = random.Random(seed)
    items, seen = [], set()
    while len(items) < count:
        a, d, n = rng.randint(4, 15), rng.randint(2, 9), rng.randint(8, 30)
        key = (a, d, n)
        if key in seen:
            continue
        seen.add(key)
        total = n * (2 * a + (n - 1) * d) // 2
        last = a + (n - 1) * d
        q = (
            f"The first term of an arithmetic series is {a}. Its common "
            f"difference is {d}, and it contains {n} terms. Calculate its sum."
        )
        demo = (
            f"S_{n} = {n}/2 [2({a}) + ({n} - 1)({d})]\n"
            f"S_{n} = {n}/2 [{2*a + (n-1)*d}] = {total}"
        )
        steps = [
            _step(1, "Substitute into the arithmetic-series sum formula",
                  [f"S_{n} = {n}/2[2({a})+({n}-1)({d})]", "S_n=n/2(2a+(n-1)d)"]),
            _step(2, "State the sum", [f"S_{n}={total}", str(total)], final=True),
            _step(1, "Use the first and last terms", [f"S_{n}={n}/2({a}+{last})"], group="B"),
            _step(2, "State the sum", [f"S_{n}={total}", str(total)], group="B", final=True),
        ]
        items.append(_base(
            len(items) + 1, "2.1.1", q, f"S_{n} = {total}", demo,
            ["1 mark: correct sum formula substitution", "1 mark: correct sum"],
            steps,
            "using the nth-term formula when the question asks for a sum.",
            "Use S_n = n/2[2a+(n-1)d], then substitute each value.",
            "Keep T_n (one term) separate from S_n (a total).",
            "Check that your formula calculates a sum, not just the last term.",
            "Show the formula substitution before the final value.",
            parameters={"a": a, "d": d, "n": n},
            alternative_working=[
                f"L = {a} + ({n} - 1)({d}) = {last}",
                f"S_{n} = {n}/2({a} + {last}) = {total}",
                str(total),
            ],
        ))
    return items


def gen_2_1_2(count=30, seed=20241125):
    rng = random.Random(seed)
    items, seen = [], set()
    while len(items) < count:
        a, d = rng.randint(3, 12), rng.randint(2, 9)
        original_count = rng.randint(10, 25)
        added_count = rng.randint(12, 45)
        final_count = original_count + added_count
        key = (a, d, original_count, final_count)
        if key in seen:
            continue
        seen.add(key)
        original_sum = original_count * (2*a + (original_count-1)*d) // 2
        total_sum = final_count * (2*a + (final_count-1)*d) // 2
        added_sum = total_sum - original_sum
        intercept = a - d
        shifted_intercept = a + (original_count - 1)*d
        q = (
            f"An arithmetic series starts with first term {a} and common "
            f"difference {d}. Its first {original_count} terms have sum "
            f"S_{original_count}={original_sum}. The series is extended to "
            f"{final_count} terms, whose total is S_{final_count}={total_sum}. "
            "Using sigma notation, write an equation for the sum of the added terms."
        )
        a_sigma = (
            f"sum from n={original_count+1} to {final_count} "
            f"({d}n{intercept:+d}) = {added_sum}"
        )
        b_sigma = (
            f"sum from k=1 to {added_count} "
            f"({d}k+{shifted_intercept}) = {added_sum}"
        )
        demo = (
            f"T_n = {a} + (n-1)({d})\n"
            f"T_n = {d}n{intercept:+d}\n"
            f"S_{final_count} - S_{original_count} = {total_sum} - {original_sum} = {added_sum}\n"
            f"Shifted term: T_{{m+k}} = {d}k+{shifted_intercept}\n"
            f"Method A: {a_sigma}\n"
            f"Method B: {b_sigma}\n"
            "The second form uses k=1 for the first added term, so its constant "
            "is the original term at position m+1."
        )
        steps = []
        for group in ("A", "B"):
            first_forms = (
                [f"T_n={d}n{intercept:+d}", f"T_n={a}+(n-1){d}"]
                if group == "A" else
                [f"T_{{m+k}}={d}k+{shifted_intercept}",
                 f"T_{{{original_count}+k}}={d}k+{shifted_intercept}"]
            )
            sigma = a_sigma if group == "A" else b_sigma
            steps.extend([
                _step(1, "State the arithmetic general term", first_forms, group=group),
                _step(2, "Subtract the original sum from the extended sum",
                      [f"S_{final_count}-S_{original_count}={total_sum}-{original_sum}",
                       f"{total_sum}-{original_sum}={added_sum}"], group=group),
                _step(3, "Write the sum of added terms in sigma notation",
                      [sigma, sigma.replace("sum from", "Σ")], group=group),
                _step(4, "State the sum of added terms", [str(added_sum)],
                      group=group, final=True),
            ])
        items.append(_base(
            len(items) + 1, "2.1.2", q,
            f"{a_sigma} OR {b_sigma}", demo,
            ["1 mark: correct general term", "1 mark: subtract the original sum",
             "1 mark: valid sigma notation", "1 mark: correct sum"],
            steps,
            "repeating the original terms or shifting the index without shifting the term rule.",
            "Use S_N-S_m and then write either original-index or shifted-index sigma notation.",
            "Both sum bounds are inclusive; the number added is N-m.",
            "If k starts at 1, substitute the first added position into T_n.",
            "Show the subtraction, sigma limits, summand, and answer.",
            grader_answer=str(added_sum),
            parameters={"a": a, "d": d, "original_terms": original_count,
                        "extended_terms": final_count, "added_terms": added_count,
                        "original_sum": original_sum, "extended_sum": total_sum},
            alternative_working=[
                f"T_{{m+k}} = {d}k + {shifted_intercept}",
                f"S_{final_count} - S_{original_count} = {total_sum} - {original_sum} = {added_sum}",
                b_sigma,
                str(added_sum),
            ],
        ))
    return items


def gen_2_2_1(count=30, seed=20241126):
    rng = random.Random(seed)
    items, seen = [], set()
    while len(items) < count:
        n = rng.randint(12, 99)
        c = rng.randint(10, 1500)
        key = (n, c)
        if key in seen:
            continue
        seen.add(key)
        given = n*n - 2*n + c
        difference = 2*(n-1)-1
        target = given - difference
        q = (
            "The first differences of a quadratic pattern are 1; 3; 5; ... . "
            f"If T_{n}={given}, calculate T_{n-1}."
        )
        demo = (
            f"The difference from T_{n-1} to T_{n} is the ({n-1})th first difference.\n"
            f"D_{n-1}=2({n-1})-1={difference}\n"
            f"T_{n}=T_{n-1}+{difference}, so T_{n-1}={given}-{difference}={target}"
        )
        steps = [
            _step(1, "Find the first difference between T_(n-1) and T_n",
                  [f"2({n-1})-1={difference}", f"D_{n-1}={difference}"]),
            _step(2, "Subtract that difference from T_n",
                  [f"{given}-{difference}={target}", f"T_{n-1}={given}-{difference}"]),
            _step(3, "State T_(n-1)", [f"T_{n-1}={target}", str(target)], final=True),
            _step(1, "State the indexed first difference", [f"D_{n-1}={difference}"], group="B"),
            _step(2, "Rearrange T_n = T_(n-1) + D_(n-1)", [f"T_{n-1}={given}-{difference}={target}"], group="B"),
            _step(3, "State T_(n-1)", [f"T_{n-1}={target}", str(target)], group="B", final=True),
        ]
        items.append(_base(
            len(items) + 1, "2.2.1", q, f"T_{n-1} = {target}", demo,
            ["1 mark: correct first difference at position n-1",
             "1 mark: correct relationship to T_n", "1 mark: correct value"],
            steps,
            "using the difference at position n rather than the difference joining these two terms.",
            "The difference between T_(n-1) and T_n is D_(n-1).",
            "The first-difference index names the earlier term in the pair.",
            "Subtract D_(n-1) from T_n to recover T_(n-1).",
            "Write the indexed difference before subtracting.",
            parameters={"term_index": n, "constant": c, "given_term": given,
                        "target_index": n-1, "difference": difference,
                        "target_term": target},
            alternative_working=[
                f"D_{n-1} = 2({n-1}) - 1 = {difference}",
                f"T_{n-1} = T_n - D_{n-1} = {given} - {difference} = {target}",
                f"T_{n-1} = {target}",
                str(target),
            ],
        ))
    return items


def gen_2_2_2(count=30, seed=20241127):
    rng = random.Random(seed)
    items, seen = [], set()
    while len(items) < count:
        first_difference = rng.randint(1, 8)
        third_term = rng.randint(12, 100)
        key = (first_difference, third_term)
        if key in seen:
            continue
        seen.add(key)
        a = 1
        b = first_difference - 3
        c = third_term - 3*first_difference
        formula = f"T_n = n^2{_signed_n_term(b)}{_signed_constant(c)}"
        q = (
            f"The first differences of a quadratic pattern are {first_difference}; "
            f"{first_difference+2}; {first_difference+4}; {first_difference+6}; ... . "
            f"Given T_3={third_term}, determine T_n."
        )
        demo = (
            f"Second difference = 2.\n"
            f"2a=2.\n"
            f"a=1.\n"
            f"First difference: {first_difference}=3a+b, so b={b}.\n"
            f"T_3={third_term}=9(1)+3({b})+c, so c={c}.\n"
            f"{formula}"
        )
        steps = [
            _step(1, "Relate the second difference to 2a", ["2a=2", "second difference=2"]),
            _step(2, "Find a", ["a=1"]),
            _step(3, "Use the first difference to find b",
                  [f"{first_difference}=3a+b", f"b={b}"]),
            _step(4, "Use T_3 to find c",
                  [f"{third_term}=9+3({b})+c", f"c={c}"]),
            _step(5, "State the general term", [formula], final=True),
            _step(1, "Find a from the second difference", ["2a=2", "a=1"], group="B"),
            _step(2, "Find b from the first difference", [f"{first_difference}=3a+b", f"b={b}"], group="B"),
            _step(3, "Recover T_1 from T_3 and the first differences",
                  [
                      f"T_1={third_term}-{first_difference}-{first_difference+2}={a+b+c}",
                      f"T_1=T_3-({first_difference}+{first_difference+2})={a+b+c}",
                  ], group="B"),
            _step(4, "Use T_1 to find c", [f"{a+b+c}={a}+({b})+c", f"c={c}"], group="B"),
            _step(5, "State the general term", [formula], group="B", final=True),
        ]
        items.append(_base(
            len(items) + 1, "2.2.2", q, formula, demo,
            ["1 mark: use the second difference", "1 mark: correct a",
             "1 mark: correct b", "1 mark: correct c", "1 mark: correct general term"],
            steps,
            "using the second difference itself as a instead of halving it.",
            "For T_n=an^2+bn+c, the constant second difference is 2a.",
            "Find a, then use the first difference for b and T_3 for c.",
            "Substitute T_3 into the formula and check the resulting value.",
            "Show the second difference, coefficients, and final formula.",
            parameters={"first_difference": first_difference,
                        "second_difference": 2, "third_term": third_term,
                        "a": a, "b": b, "c": c},
            alternative_working=[
                "2a = 2, so a = 1",
                f"{first_difference} = 3a + b, so b = {b}",
                f"T_1 = T_3 - ({first_difference} + {first_difference+2}) = {a+b+c}",
                f"T_1 = a + b + c, so c = {c}",
                formula,
            ],
        ))
    return items


GENERATORS = {
    "2.1.1": gen_2_1_1,
    "2.1.2": gen_2_1_2,
    "2.2.1": gen_2_2_1,
    "2.2.2": gen_2_2_2,
}


def generate_pools(count=30, seed=20241124):
    """Generate deterministic, independently seeded pools for all Q2 parts."""
    return {
        subquestion: generator(count=count, seed=seed + index)
        for index, (subquestion, generator) in enumerate(GENERATORS.items())
    }
