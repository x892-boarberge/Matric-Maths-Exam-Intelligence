# Superset deployment contract

Use only a dedicated synthetic aggregate database, never the learner store.
Publish institutional_summary output as a read-only SQL table with province,
district, school, classroom, grouping_id, learners, mean_mark and sample_sd.
Configure a separate Superset service with its own metadata database, secrets,
authentication and read-only analytics credentials. Do not expose learner IDs.
Filter each dashboard to one grouping_id to prevent double counting rollups.
Suppress small groups before any real-data deployment; no real-data publication
is authorized. This is a deployment specification, not a running dashboard.
