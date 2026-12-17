import sqlite3
import pytest

from src.tutor.historical_research_store import analyze_database, fit_nested_gaussian


@pytest.fixture
def evidence_db(tmp_path):
    path = tmp_path / "research.db"
    with sqlite3.connect(path) as c:
        c.executescript("""
        CREATE TABLE research_assessment (
          learner_id TEXT, assessment_id TEXT, origin TEXT, purpose TEXT,
          assisted INTEGER, previously_exposed INTEGER,
          mathematically_verified INTEGER, passed INTEGER, timestamp TEXT);
        CREATE TABLE research_membership (
          learner_id TEXT, start TEXT, end TEXT, path_json TEXT);
        """)
        c.executemany("INSERT INTO research_assessment VALUES (?,?,?,?,?,?,?,?,?)",
                      [(lid, "x", "synthetic", "independent_reassessment", assisted,
                        0, 1, passed, "2026-07-01T00:00:00+00:00")
                       for lid, assisted, passed in [("a",0,1),("b",0,0),("c",2,1)]])
        c.executemany("INSERT INTO research_membership VALUES (?,?,?,?)",
                      [(lid, "2026-01-01T00:00:00+00:00", None, '["p","d","s","c"]')
                       for lid in ("a","b","c")])
    return path


def test_sql_roundtrip(evidence_db):
    before = evidence_db.read_bytes()
    r = analyze_database(evidence_db, assessment_id="x", origin="synthetic")
    assert r["n"] == 2
    assert r["observed_success_rate"] == .5
    assert r["exclusions"]["ineligible_record"] == 1
    assert r["within_classroom_sum_squares"] == pytest.approx(.5)
    assert evidence_db.read_bytes() == before


def test_missing_database_not_created(tmp_path):
    path = tmp_path / "absent.db"
    with pytest.raises(sqlite3.OperationalError):
        analyze_database(path, assessment_id="x")
    assert not path.exists()


def test_missing_schema_fails_closed(tmp_path):
    path = tmp_path / "empty.db"
    with sqlite3.connect(path):
        pass
    with pytest.raises(sqlite3.OperationalError):
        analyze_database(path, assessment_id="x")


def test_parameterized_assessment(evidence_db):
    r = analyze_database(evidence_db, assessment_id="' OR 1=1 --", origin="synthetic")
    assert r["n"] == 0


def test_reml_boundary_seed_421():
    pytest.importorskip("statsmodels")
    import numpy as np
    rng = np.random.default_rng(421)
    paths, outcomes = [], []
    for p in range(12):
        u = rng.normal(0, 2)
        for d in range(3):
            v = rng.normal(0, 3)
            for s in range(3):
                w = rng.normal(0, 4)
                for c in range(3):
                    z = rng.normal(0, 5)
                    for _ in range(8):
                        paths.append(tuple(map(str, (p,d,s,c))))
                        outcomes.append(50+u+v+w+z+rng.normal(0,6))
    result = fit_nested_gaussian(outcomes, paths)
    assert not result["population_claim_authorized"]
    if result["status"] == "conditional_reml_fit":
        for name, expected in dict(province=4,district=9,school=16,classroom=25,residual=36).items():
            assert expected * .2 < result["variance_components"][name] < expected * 3
    else:
        assert result["status"] == "fit_warning"
        assert result["warnings"]
        assert "variance_components" not in result


def test_reml_rejects_binary():
    pytest.importorskip("statsmodels")
    with pytest.raises(ValueError):
        fit_nested_gaussian([0,1]*20, [("p","d","s","c")]*40)


def test_reml_orthogonal_balanced_control():
    """Exact balanced Gaussian-model REML oracle using orthogonal contrasts.

    Construct each stratum with known mean square, rather than relying on
    a lucky random seed. Expected REML components are interior and positive.
    """
    pytest.importorskip("statsmodels")
    import math
    paths, outcomes = [], []
    # 8 provinces, 2 children per level, 4 observations per classroom.
    # Expected mean squares from bottom to top: 36,136,264,408,536.
    # Orthogonal +/- contrasts with amplitudes adjusted for stratum df.
    sizes = [8, 16, 32, 64, 256]
    dfs = [7, 8, 16, 32, 192]
    ms = [536, 408, 264, 136, 36]
    amps = [math.sqrt(m*d/256) for m,d in zip(ms,dfs)]
    for p in range(8):
        for d in range(2):
            for s in range(2):
                for c in range(2):
                    for i in range(4):
                        paths.append(tuple(map(str,(p,d,s,c))))
                        signs = [(-1)**p,(-1)**d,(-1)**s,(-1)**c,(-1)**i]
                        outcomes.append(50+sum(a*b for a,b in zip(amps,signs)))
    result = fit_nested_gaussian(outcomes, paths)
    assert result["status"] == "conditional_reml_fit", result
    # Province replication is 32; district 16; school 8; classroom 4.
    expected = dict(province=4,district=9,school=16,classroom=25,residual=36)
    for name, value in expected.items():
        assert result["variance_components"][name] == pytest.approx(value, rel=.03)
