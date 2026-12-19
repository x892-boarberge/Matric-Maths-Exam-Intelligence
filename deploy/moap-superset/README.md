# Synthetic dashboard service

Install an audited, pinned Apache Superset release in a separate environment.
Set SUPERSET_CONFIG_PATH to the absolute path of superset_config.py.
Set SUPERSET_SECRET_KEY to a unique random secret and SUPERSET_METADATA_URI
to a dedicated metadata database. Never commit either value.
Run superset db upgrade, superset fab create-admin, and superset init.
For local development only, run superset run -h 127.0.0.1 -p 8088.
Connect a separate read-only analytics database containing the output of
moap_dashboard.publish_snapshot. Register synthetic_institutional_summary
as a dataset. Create charts using grouping_id 0 (classroom), 1 (school),
3 (district), 7 (province), or 15 (national), one level per chart.
Use mean_mark as a preaggregated value, not an unweighted average across
groups. Do not enable anonymous access or upload individual learner data.
This configuration has not been deployed or security-tested.
