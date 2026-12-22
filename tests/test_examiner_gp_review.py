import json

from scripts.stage_examiner_gp_review import PACKET, build


def test_committed_packet_matches_regenerated_math_and_native_behavior():
    actual = build()
    assert actual == json.loads(PACKET.read_text(encoding="utf-8"))
    assert not actual["production_authorized"]
    for row in actual["pools"].values():
        assert row["native_controls_passed"] == row["native_controls_attempted"] == 50
        assert row["independent_maths_passed"] == 10
        assert not row["failures"]
