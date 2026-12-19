"""Synthetic institutional analytics interchange; no operational writes."""
from .analytics_projection import SCHEMA, institutional_summary

def arrow_summary(records):
    import pyarrow as pa
    import polars as pl
    validated = SCHEMA.validate(records, lazy=True)
    frame = pl.from_pandas(validated)
    summary = institutional_summary(frame.to_pandas())
    return pa.Table.from_pandas(summary, preserve_index=False)

def export_summary(records, destination):
    import pyarrow.parquet as pq
    with open(destination, "xb") as stream:
        pq.write_table(arrow_summary(records), stream)
