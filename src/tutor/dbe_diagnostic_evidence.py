"""Read-only bridge from the collected DBE v9 diagnostic rows to Tutor IDs.

The bridge deliberately supports one integration slice: 2025 P1 Question 2.
It preserves blank subquestion references and coarse skill attributions rather
than filling them by guesswork.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DIAGNOSTIC_PATH = ROOT / "data" / "processed" / "diagnostics" / "diagnostic_errors_v9.csv"
SKILL_MAP_PATH = ROOT / "data" / "processed" / "diagnostics" / "diagnostic_errors_with_skill.csv"
MANIFEST_PATH = ROOT / "data" / "processed" / "diagnostics" / "diagnostic_manifest.json"
MEMO_PATH = ROOT / "data" / "processed" / "memo_answers" / "memo_answers_2025_P1.csv"
REPORT_PATH = ROOT / "data" / "raw" / "diagnostic_reports" / "2025_maths_diagnostic_part1.pdf"
REPORT_PARSER_PATH = ROOT / "scripts" / "parse_diagnostic_v9.py"

QUESTION_ID = "2025_P1_Q2"
QUESTION_KEY = ("2025", "P1", "2")

# These mappings are intentionally explicit and narrow. They link only source
# rows with an exact subquestion reference and a corroborated canonical skill.
TUTOR_LINKS = {
    "2.1.1": {
        "skill_id": "sequences.gp.ratio",
        "misconceptions": [{
            "misconception_id": "M_SEQ_TYPE_CONFUSION",
            "pattern_id": "geometric_series_treated_as_arithmetic",
            "supported_aspect": "The working equates adjacent differences for a question that states a geometric series.",
        }],
        "unsupported_documented_aspects": [
            "failure to cross-multiply or expand correctly",
            "substituting the required value instead of proving it",
        ],
    },
    "2.1.3": {
        "skill_id": "sequences.gp.sum_infinity",
        "misconceptions": [{
            "misconception_id": "M_SEQ_INFINITY",
            "pattern_id": "invalid_ratio_or_finite_sum_formula_for_infinite_series",
            "supported_aspect": "The working uses an out-of-range ratio for an infinite sum or applies the finite-sum formula.",
        }],
        "unsupported_documented_aspects": [],
    },
    "2.2.1": {
        "skill_id": "sequences.ap.difference",
        "misconceptions": [{
            "misconception_id": "M_SEQ_ARITH_FORMULA",
            "pattern_id": "common_difference_reported_instead_of_term_difference",
            "supported_aspect": "The working gives d=4 as the requested difference instead of comparing T_14 and T_6.",
        }],
        "unsupported_documented_aspects": [],
    },
    "2.2.2": {
        "skill_id": "sequences.ap.sum",
        "misconceptions": [{
            "misconception_id": "M_SEQ_SIGMA_COUNT",
            "pattern_id": "sigma_count_omits_inclusive_endpoint",
            "supported_aspect": "The working uses 117-k as the number of terms instead of (117-k)+1.",
        }],
        "unsupported_documented_aspects": [
            "first-term substitution error 4(1)-1 instead of 4k-1",
        ],
    },
}

ROOT_CAUSE_HYPOTHESES = {
    "2.1.1": [{
        "hypothesis_id": "2025_P1_Q2.1.1.ratio_vs_difference",
        "misconception_id": "M_SEQ_TYPE_CONFUSION",
        "hypothesis": "The learner may be applying a familiar equal-differences rule whenever a sequence is shown.",
        "claim_type": "educator_hypothesis",
        "established": False,
        "probe": {
            "prompt": "For 8, -4, 2, which is constant: adjacent differences or adjacent ratios?",
            "expected_indicator": "The learner identifies the ratio as constant and the differences as non-constant.",
        },
    }],
    "2.1.3": [{
        "hypothesis_id": "2025_P1_Q2.1.3.convergence_rule",
        "misconception_id": "M_SEQ_INFINITY",
        "hypothesis": "The learner may not know the convergence condition, or may know it but omit it when selecting a formula.",
        "claim_type": "educator_hypothesis",
        "established": False,
        "probe": {
            "prompt": "Does a geometric series with r=2 have a sum to infinity? State the condition you use.",
            "expected_indicator": "The learner rejects convergence because |r| is not less than 1.",
        },
    }],
    "2.2.1": [{
        "hypothesis_id": "2025_P1_Q2.2.1.term_gap",
        "misconception_id": "M_SEQ_ARITH_FORMULA",
        "hypothesis": "The learner may read 'difference between two terms' as asking for the common difference.",
        "claim_type": "educator_hypothesis",
        "established": False,
        "probe": {
            "prompt": "For T_n=4n-1, calculate T_14-T_6.",
            "expected_indicator": "The learner uses the eight-position gap and obtains 32, not just d=4.",
        },
    }],
    "2.2.2": [{
        "hypothesis_id": "2025_P1_Q2.2.2.inclusive_count",
        "misconception_id": "M_SEQ_SIGMA_COUNT",
        "hypothesis": "The learner may subtract the lower index without including the upper endpoint count.",
        "claim_type": "educator_hypothesis",
        "established": False,
        "probe": {
            "prompt": "How many indices are included from p=k through p=117, inclusive?",
            "expected_indicator": "The learner writes 117-k+1, or 118-k.",
        },
    }],
}


def _read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _normalize_question_id(question_id):
    if not isinstance(question_id, str):
        raise ValueError("question_id must be a string")
    match = re.fullmatch(r"2025_P1_Q2(?:\.(\d+(?:\.\d+)*))?", question_id.strip())
    if not match:
        raise ValueError("diagnostic bridge supports only 2025_P1_Q2")
    suffix = match.group(1)
    # Tutor IDs omit the top-level question number from the subquestion
    # suffix (Q2.1.1), while the DBE v9 rows retain it (2.1.1).
    source_subquestion = f"2.{suffix}" if suffix else None
    return QUESTION_ID, source_subquestion


def _manifest_status():
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = []
    entry = next(
        (item for item in manifest
         if str(item.get("year")) == "2025"),
        None,
    ) if isinstance(manifest, list) else None
    manifest_name = entry.get("filename") if isinstance(entry, dict) else None
    return {
        "manifest_verified": bool(entry and entry.get("verified")),
        "manifest_filename": manifest_name,
        "manifest_filename_matches_parser_input": (
            Path(str(manifest_name)).name == REPORT_PATH.name
            if manifest_name else False
        ),
        "report_asset": REPORT_PATH.relative_to(ROOT).as_posix(),
        "report_asset_present": REPORT_PATH.is_file(),
        "parser_input_asset": REPORT_PATH.relative_to(ROOT).as_posix(),
        "parser_script_present": REPORT_PARSER_PATH.is_file(),
        "chapter_page_start": entry.get("chapter_page_start") if entry else None,
        "chapter_page_end": entry.get("chapter_page_end") if entry else None,
        "manifest_filename_mismatch_note": (
            "The manifest names 2025_maths_diagnostic.pdf, while the v9 parser "
            "reads the existing 2025_maths_diagnostic_part1.pdf."
            if manifest_name and Path(str(manifest_name)).name != REPORT_PATH.name
            else None
        ),
    }


def _source_page(text):
    match = re.search(r"\b(\d{3})\s+Diagnostic Report 2025", text or "")
    return int(match.group(1)) if match else None


def _source_reference_status(manifest, page_number):
    if (
        manifest["manifest_filename_matches_parser_input"]
        and manifest["manifest_verified"]
        and manifest["report_asset_present"]
        and manifest["parser_script_present"]
    ):
        return "verified_against_manifest_and_parser_input"
    if manifest.get("manifest_filename") and not manifest.get(
        "manifest_filename_matches_parser_input"
    ):
        return (
            "collected_dbe_row_with_embedded_page_but_manifest_filename_mismatch"
            if page_number is not None else
            "collected_dbe_row_without_page_marker_manifest_filename_mismatch"
        )
    return (
        "collected_dbe_row_with_embedded_page_source_manifest_unavailable"
        if page_number is not None else
        "collected_dbe_row_without_page_marker_source_manifest_unavailable"
    )


def _finding_id(row):
    material = "\0".join((
        row.get("year", ""), row.get("paper", ""),
        row.get("question_number", ""), row.get("subquestion_ref", ""),
        row.get("source_section", ""), row.get("error_class", ""),
        row.get("error_text", ""), row.get("suggestion_text", ""),
    ))
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]
    ref = row.get("subquestion_ref") or "question-level"
    return f"DBE-2025-P1-Q2-{ref}-{row.get('source_section','unknown')}-{digest}"


def _skill_corroboration():
    enriched = _read_csv(SKILL_MAP_PATH) if SKILL_MAP_PATH.is_file() else []
    memo = _read_csv(MEMO_PATH) if MEMO_PATH.is_file() else []
    exact_skill_by_subquestion = {}
    for row in memo:
        if row.get("year") == "2025" and row.get("paper") == "P1" and row.get("question_number") == "2":
            exact_skill_by_subquestion[row.get("subquestion", "")] = row.get("skill_id")
    enriched_by_key = {}
    for row in enriched:
        if row.get("year") == "2025" and row.get("paper") == "P1" and row.get("question_number") == "2":
            key = (row.get("subquestion_ref", ""), row.get("error_text", ""))
            enriched_by_key[key] = row
    return exact_skill_by_subquestion, enriched_by_key


def load_question_findings(question_id="2025_P1_Q2"):
    """Load v9 records for this exact question without filling missing refs."""
    parent_id, requested_subquestion = _normalize_question_id(question_id)
    if not DIAGNOSTIC_PATH.is_file():
        raise FileNotFoundError(f"collected diagnostic dataset is missing: {DIAGNOSTIC_PATH}")
    rows = _read_csv(DIAGNOSTIC_PATH)
    skill_by_subq, enriched_by_key = _skill_corroboration()
    manifest = _manifest_status()
    findings = []
    for row_number, row in enumerate(rows, start=2):
        if (
            row.get("year") != "2025"
            or row.get("paper") != "P1"
            or row.get("question_number") != "2"
            or row.get("source") != "DBE diagnostic"
        ):
            continue
        raw_subquestion = (row.get("subquestion_ref") or "").strip()
        if requested_subquestion is not None and raw_subquestion != requested_subquestion:
            continue
        source_text = (row.get("error_text") or row.get("suggestion_text") or "").strip()
        source_section = row.get("source_section") or "unknown"
        exact_ref = raw_subquestion if re.fullmatch(r"2\.\d+\.\d+", raw_subquestion) else None
        enriched = enriched_by_key.get((raw_subquestion, row.get("error_text") or ""))
        linked_skill = None
        skill_status = "unmapped"
        if exact_ref and exact_ref in TUTOR_LINKS:
            memo_skill = skill_by_subq.get(exact_ref)
            enriched_skill = enriched.get("skill_id") if enriched else None
            attribution = enriched.get("attribution_level") if enriched else None
            contracted_skill = TUTOR_LINKS[exact_ref]["skill_id"]
            if (
                memo_skill == contracted_skill
                and enriched_skill == contracted_skill
                and attribution == "primary"
            ):
                linked_skill = contracted_skill
                skill_status = "corroborated_by_memo_and_primary_skill_map"
            else:
                skill_status = "skill_mapping_conflict_or_missing"
        elif enriched and enriched.get("attribution_level") != "primary":
            skill_status = "coarse_keyword_mapping_not_used_as_exact"

        link_contract = TUTOR_LINKS.get(exact_ref) if exact_ref else None
        linked_misconceptions = (
            list(link_contract["misconceptions"])
            if link_contract and linked_skill else []
        )
        findings.append({
            "finding_id": _finding_id(row),
            "question_id": parent_id,
            "year": 2025,
            "paper": "P1",
            "question_number": "2",
            "subquestion_ref": raw_subquestion or None,
            "scope": "subquestion" if exact_ref else "question_level_unscoped",
            "source_section": source_section,
            "evidence_kind": (
                "dbe_documented_error" if source_section == "errors"
                else "dbe_documented_recommendation"
            ),
            "source_label": row.get("source"),
            "source_dataset": DIAGNOSTIC_PATH.relative_to(ROOT).as_posix(),
            "source_dataset_row": row_number,
            "source_text": source_text,
            "error_class": row.get("error_class") or None,
            "source_page_number": _source_page(source_text),
            "page_reference_status": (
                "embedded_page_marker" if _source_page(source_text) is not None
                else "not_recorded_in_v9_row"
            ),
            "source_document": dict(manifest),
            "source_reference_verified": bool(
                row.get("source") == "DBE diagnostic"
                and manifest["manifest_verified"]
                and manifest["report_asset_present"]
                and manifest["parser_script_present"]
                and manifest["manifest_filename_matches_parser_input"]
            ),
            "source_reference_status": _source_reference_status(
                manifest, _source_page(source_text)
            ),
            "skill_id": linked_skill,
            "skill_mapping_status": skill_status,
            "coarse_skill_candidates": (
                [value for value in (
                    enriched.get("skill_id"), enriched.get("skill_id.1")
                ) if value]
                if enriched and skill_status == "coarse_keyword_mapping_not_used_as_exact"
                else []
            ),
            "misconception_links": linked_misconceptions,
            "unsupported_documented_aspects": (
                list(link_contract["unsupported_documented_aspects"])
                if link_contract and linked_skill else []
            ),
            "root_cause_hypotheses": (
                list(ROOT_CAUSE_HYPOTHESES.get(exact_ref, []))
                if exact_ref else []
            ),
        })
    return {
        "question_id": parent_id,
        "year": 2025,
        "paper": "P1",
        "question_number": "2",
        "findings": findings,
        "source_status": dict(manifest),
        "limitations": [
            "A blank subquestion_ref remains question-level; no subquestion is inferred.",
            "A source page is returned only when the v9 row itself carries a report page marker.",
            "Question performance percentages are not learner misconception prevalence.",
        ],
    }


def findings_for_misconception(question_id, misconception_id):
    evidence = load_question_findings(question_id)
    return [
        finding
        for finding in evidence["findings"]
        if any(link.get("misconception_id") == misconception_id
               for link in finding.get("misconception_links", []))
    ]


def tutor_support_for_question(question_id):
    parent_id, subquestion = _normalize_question_id(question_id)
    evidence = load_question_findings(parent_id if subquestion is None else question_id)
    supported = []
    unsupported = []
    for finding in evidence["findings"]:
        links = finding.get("misconception_links") or []
        if links:
            supported.extend({
                "finding_id": finding["finding_id"],
                "subquestion_ref": finding["subquestion_ref"],
                **link,
                "status": "pattern_implemented",
            } for link in links)
            if finding.get("unsupported_documented_aspects"):
                unsupported.append({
                    "finding_id": finding["finding_id"],
                    "subquestion_ref": finding["subquestion_ref"],
                    "reason": "Only part of this documented error row has an implemented tutor pattern.",
                    "documented_aspects_not_supported": finding[
                        "unsupported_documented_aspects"
                    ],
                })
        elif finding.get("source_section") == "errors":
            unsupported.append({
                "finding_id": finding["finding_id"],
                "subquestion_ref": finding["subquestion_ref"],
                "reason": (
                    "No exact subquestion mapping or supported misconception link is available."
                    if not finding["subquestion_ref"] else
                    "The documented error aspect is not identified by a current supported pattern."
                ),
                "documented_aspects_not_supported": finding.get(
                    "unsupported_documented_aspects", []
                ),
            })
    return {"supported": supported, "unsupported_or_unscoped": unsupported}


def root_cause_hypotheses(question_id):
    evidence = load_question_findings(question_id)
    return [
        hypothesis
        for finding in evidence["findings"]
        for hypothesis in finding.get("root_cause_hypotheses", [])
    ]
