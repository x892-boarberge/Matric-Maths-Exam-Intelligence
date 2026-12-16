# Parallel work ownership — v2

| Agent | Additive draft-only paths | Protected read-only paths |
|---|---|---|
| Scientist | experiments/research-agent, reports/research-agent | src/tutor, data, original tests, S7 ledgers |
| Statistician | experiments/statistics-agent, reports/statistics-agent | Same, especially existing Wilson/Bayesian code |
| Methodologist | experiments/methodology-agent, reports/methodology-agent | All core content and approved research outcomes |
| Forecaster | experiments/forecast-agent, reports/forecast-agent | Historic data and approved forecast cutoff |
| Experience | prototypes/experience-agent | Existing learner/UI source and tutor engine |
| Learning tools | prototypes/learning-tools-agent | Question generator, rubric, pools and memos |
| Family/community | prototypes/family-community-agent | Learner identities and all real accounts |
| Security | reports/security-agent | Protected source; report proposed controls only |
| QA | reports/independent-qa | Source is read-only; cannot self-approve |
| Integrator | docs/agent-integration | All protected code and sources until approved |

**Do not run all write agents in a shared dirty workspace.** One reviewed checkpoint is required before branch/worktree isolation. In a read-only first cycle, the lead can delegate exploration without any writes. Role instructions are not filesystem ACLs; enforce boundaries through actual worktrees/permissions, path-based code review and release-gate tests.
