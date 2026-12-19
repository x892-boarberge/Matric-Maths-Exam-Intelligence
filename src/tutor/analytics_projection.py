"""Experimental synthetic-only analytical projection; no operational writes."""
import pandas as pd
import pandera.pandas as pa
import duckdb

LEVELS = ("province", "district", "school", "classroom")
SCHEMA = pa.DataFrameSchema({
    "learner_id": pa.Column(str, pa.Check.str_length(min_value=1), unique=True),
    **{level: pa.Column(str, pa.Check.str_length(min_value=1)) for level in LEVELS},
    "origin": pa.Column(str, pa.Check.isin(["synthetic"])),
    "mark": pa.Column(float, pa.Check.in_range(0, 100)),
}, strict=True, coerce=False)

def institutional_summary(records: pd.DataFrame) -> pd.DataFrame:
    """One independent assessment per learner, percentage marks, synthetic only."""
    validated = SCHEMA.validate(records, lazy=True)
    with duckdb.connect(":memory:") as conn:
        conn.register("evidence", validated)
        return conn.execute("""
            SELECT province, district, school, classroom,
                   GROUPING_ID(province,district,school,classroom) AS grouping_id,
                   COUNT(*) AS learners, AVG(mark) AS mean_mark,
                   STDDEV_SAMP(mark) AS sample_sd
            FROM evidence
            GROUP BY ROLLUP(province,district,school,classroom)
            ORDER BY grouping_id, province, district, school, classroom
        """).df()
