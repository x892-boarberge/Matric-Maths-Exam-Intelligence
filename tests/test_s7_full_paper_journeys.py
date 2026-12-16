from __future__ import annotations

import tempfile
from pathlib import Path

from src.tutor.learner_store import open_store
from src.tutor.whole_paper_quality_gate import ROOT, _run_full_paper_journeys, build_paper_inventory


def test_full_paper_journeys_are_seeded_stratified_and_keep_blocked_cases_out_of_passes():
    inventory = build_paper_inventory(2024, "P1")
    # All current source subquestions have content. Inject one deliberate
    # inventory gap to retain a regression check that blocked cases cannot pass.
    next(row for row in inventory["subquestions"] if row["question_id"] == "2024_P1_Q3.2")[
        "playbook_entry_available"
    ] = False
    with tempfile.TemporaryDirectory(prefix="methodmarker-s7-full-journey-") as temp_dir:
        store = open_store(Path(temp_dir) / "synthetic-full-paper.sqlite")
        try:
            report = _run_full_paper_journeys(2024, "P1", inventory, store, target=49, seed=20251102)
            assert report["scenario_count"] == 49
            assert report["balanced_question_distribution"]
            assert sum(report["question_distribution"].values()) == 49
            assert sum(report["status_counts"].values()) == 49
            assert report["status_counts"]["CONTENT_BLOCKED"] > 0
            assert report["full_scenario_count"] < 49
            assert report["target_scenario_count_met"] is False
            assert report["failure_count"] == 0, report["failures"][:3]
            assert report["per_question"]["2024_P1_Q3.1"]["journeys_passed"] == 1
            assert report["per_question"]["2024_P1_Q4.4"]["journeys_passed"] == 1
            attempt_ids = [row[0] for row in store.conn.execute("SELECT attempt_id FROM attempt").fetchall()]
            assert all(store.get_attempt_provenance(attempt_id) == "synthetic" for attempt_id in attempt_ids)
        finally:
            store.close()
