"""Publish synthetic aggregate snapshots to a separate SQL database."""
from .analytics_projection import institutional_summary

def publish_snapshot(records, engine, *, table="synthetic_institutional_summary"):
    if table != "synthetic_institutional_summary":
        raise ValueError("Only dedicated synthetic table allowed")
    summary=institutional_summary(records)
    with engine.begin() as connection:
        summary.to_sql(table,connection,index=False,if_exists="fail")
    return len(summary)
