# MatricMath Intelligence

South African NSC Mathematics Exam Intelligence, Learner-Error Mining and Evidence-Driven Tutoring Policy.

A data-science project that turns official NSC papers and DBE diagnostic evidence into priority bands, intervention patterns, and a rule-governed tutor policy — not a free-form solution chatbot.

## Problem

Matric Mathematics learners face recurring topic pressure and documented misconceptions. Many digital tools explain generically. Few show a clear chain from official assessment evidence to what the tutor is allowed to do next.

This repository builds that chain.

## Pipeline (status)

| Stage | Artefact | Status |
|------:|----------|--------|
| 01 | Document inventory and register | Complete |
| 02 | Collection, extraction, OCR | Complete |
| 03 | Question segmentation | Complete |
| 04 | Topic mapping (gold-calibrated) | Complete |
| 05 | Assessment exposure | Complete |
| 06 | Diagnostic error / difficulty | Complete |
| 07 | Priority engine (P1/P2) | Complete |
| 08 | Intervention specification | Complete |
| 09 | Tutor behaviour policy | Complete |
| — | Prompt contract + behavioural tests | Complete |
| — | Rule-governed tutor engine | Implemented |
| — | Math keyboard / handwriting capture | Later |
| — | 2014-2022 historical expansion | Phase B research |  

## Tutor engine (v1)

A minimal **rule-governed** tutoring engine lives under `src/tutor/`.

- **Principle:** the engine decides (diagnosis, intervention, hint level); the renderer only phrases.
- **Demo:** five diagnosis cases (Algebra, Functions, Trig, Analytical Geometry, Euclidean Geometry).
- **Tests:** 13 behavioural checks in `tests/test_tutor_engine.py` (R1–R10 style rules + five cases).

### Run the five cases

```bash
python scripts/run_five_cases.py


## Core insight

The central challenge is not only whether learners practise enough. It is which skills deserve instructional priority, given exposure, documented diagnostic error pressure, and persistence, and how a tutor can act on that evidence without becoming a solution machine.

## Paper clusters (project data, 2023-2025)

Paper 1: Calculus; Functions and Graphs

Paper 2: Trigonometry; Analytical Geometry; Euclidean Geometry

## Tutor principles (locked)

1. Never full solution first
2. Diagnose before intervening
3. One misconception target at a time
4. Hint ladder H0 to H4 (hybrid attempt-based escalation)
5. Session mastery (N08) vs skill mastery (N09)
6. At least 70 percent of interventions in a session should trace to N08
7. Persist state across disconnect (load-shedding / data drops)
8. Young-learner tone: clear, non-shaming, process-focused
9. Engine decides; LLM only phrases

## Skills demonstrated

- Multi-source educational data engineering
- PDF extraction and OCR discipline
- Question segmentation and structured tables
- Gold-calibrated topic mapping
- Exposure vs difficulty separation
- Multi-criteria priority scoring and sensitivity
- Intervention specification without content fabrication
- Policy design for an auditable AI tutor
- Testable behavioural rules (R1-R10)

## How to explore

1. Read docs/01_Problem_Framing.md
2. Review notebooks 05-07
3. Open data/processed/priority/ and data/processed/intervention/
4. Read docs/09_Tutor_Behaviour_Spec.md and docs/tutor_prompt_contract.md
5. Run: python tests/tutor_test_suite.py

## Supported commands

```bash
# Install the project and command-line entrypoint
py -m pip install -e .

# Run the full automated test suite
py -m pytest -q

# Run the project health check
py scripts/health_check.py

# Run the tutor CLI
methodmarker
```

## SQLite schema initialization

Versioned schemas are applied explicitly; constructing a `LearnerStore` does
not run the schema migration runner.

For a fresh installation, install the project, create the versioned schemas,
then start the tutor. Run these commands from the repository root:

```powershell
py -m pip install -e .
py scripts\migrate_schema.py --database data\learner_store\learners.db --create-database
methodmarker
```

The migration command creates the LearnerStore core tables, `learner_events.v2`,
`mastery_policy.v1`, `mastery_decision.v1`, `schema_migrations`, and a durable
fresh-install provenance record only through `--create-database`. That operation atomically
requires a target file that does not yet exist; it does not infer freshness
from an empty schema. Existing empty files and damaged databases require a
separately reviewed recovery or adoption procedure. Ordinary migration never
creates fresh-install provenance. Initialize cohort infrastructure after the
core migration and before the first tutoring session:

```powershell
py scripts\migrate_to_nodes.py --initialize-cohort
py scripts\migrate_hierarchy.py
methodmarker
```

The flag is authorization, not proof that a database is new. Initialization
also requires the central runner's validated, unused fresh-install record,
canonical empty source schemas, no application rows in any user table, and no
cohort history. The initialization marker is recorded in the same transaction
as cohort DDL. If learner, attempt, event, session, or other historical rows
already exist, the command stops without creating cohort tables; use a
separately reviewed adoption or recovery procedure. Rebuild and hierarchy
commands never initialize missing cohort tables. Once initialization has
started, the durable marker prevents a second fresh initialization even if
cohort-local objects are later removed.

The supported fresh-install sequence must be completed before the first
learner is loaded. It does not migrate an existing learner database. The
exclusive creation event proves that this workflow created that particular
database file; it cannot establish the history of a different file whose
contents and provenance were completely erased. A database with missing or
ambiguous provenance remains untrusted, even when its cohort tables and
central history are absent.

For an existing installation, upgrade its database before starting the tutor.
Mastery schemas remain optional unless explicitly requested:

```powershell
# Upgrade learner_events.v2 and the central registry only
py scripts\migrate_schema.py --database data\learner_store\learners.db

# Explicitly add mastery_policy.v1 and mastery_decision.v1 as well
py scripts\migrate_schema.py --database data\learner_store\learners.db --install-mastery
```

The compatibility command
`py scripts\migrate_conversation.py` only operates on an existing database
that already has `learner_events`; it does not initialize a new database. It
delegates to the central event migration, validates the complete event schema,
creates the migration registry and canonical event indexes, and records the
applied migration. It reports applied migration IDs instead of the former
per-column added/skipped summary. To target a temporary or non-default
database, pass the `--database` option.

For a pre-generation cohort database, first verify that the cohort-local ledger
is absent, the snapshot table and its complete index set match the canonical
legacy schema, and the central `schema_migrations` registry is readable and has
no cohort-history records. Then explicitly authorize the one-time generation
migration:

```powershell
py scripts\migrate_to_nodes.py --authorize-legacy-generation-bootstrap
```

This option is a human authorization, not historical proof. If cohort tables
or generation state are missing from an initialized database, or if the
central registry records prior cohort migrations, initialization stops and a
human-reviewed recovery is required. Do not use the fresh-initialization flag
to bypass surviving migration history.

There is an irreducible information-loss boundary: if every generation
artifact and central history record is erased and the remaining database is
reconstructed to exactly match the canonical pre-generation schema, software
cannot distinguish it from a genuinely old database using its contents alone.
Exact schema shape is not proof that generation tracking never existed. Keep
uncertain provenance unknown; any bootstrap after total provenance loss
requires explicit human authorization and cannot recover the erased history.

## Licence / use

Portfolio and research use. Official exam and diagnostic materials remain the property of their rights holders (for example the Department of Basic Education). This project analyses publicly available educational artefacts for research and tutoring-policy design.
## Tutor engine (v1.1)

Rule-governed NSC Mathematics tutoring prototype.

### What it does
- Diagnoses selected demo misconceptions (with answer normalisation)
- Selects interventions from `data/processed/intervention/intervention_specification_v1.csv` (N08)
- Escalates hints H0–H4 without giving full solutions first
- Detects simple disengagement (answer demand / frustration)
- Writes append-only session logs under `data/processed/tutor/logs/`

### Run five-case demo
```bash
python scripts/run_five_cases.py
