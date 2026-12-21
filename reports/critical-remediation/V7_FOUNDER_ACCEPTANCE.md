# MethodMarker V7 founder workspace — integration handoff

**Scope:** an isolated local founder application on port 8779; not a public deployment or a replacement interface design. Implementation is additive to the critical-delivery branch. Native marking, diagnosis, intervention rules, fixtures, signed pool authorization and production gates are not modified.

## Source and application
- Founder-approved V7 reference: `_tmp_v7_reference_view.html`, exact SHA-256 `f79ac1a775c674539e51e5709616e5b1aca78f365c76545d581426f8c347c38d`. The uploaded file matched this archived source byte-for-byte.
- Approved keyboard: `docs/v7/keyboard.approved.html`, SHA-256 `3f478cc22d5fc1670b39690f576acf5f3e90f451f220deaef3b69dce1643e711`. Served with a narrow, nonvisual working restore/event adapter. No substitute keyboard.
- Approved reception, faculty images, three classroom approaches and design basis preserved. Visible room navigation uses Classrooms, not Studio or lecture rooms.
- Exact historical IDs from the native catalogue: 2025 P1 (49), 2025 P2 (53), 2024 P1 (49), 2024 P2 (48). All four original PDFs are available. These counts represent 199 indexed items, not a certified complete-paper inventory. Some OCR prompts are abbreviated, corrupt or mismapped; specifically 2024 P2 Q1.1 is blocked in this UI and transport pending source reconciliation. Other source prompts must be checked against the official PDF; diagram and handwritten automatic assessment are not claimed.
- Approved keyboard submits real LaTeX to native assessment, returns actual method marks, misconception diagnosis, N08 intervention and separate presentation evidence. Variants use only existing independently authorized pools and retained ten-item selection. Variant attempts are formative, not mastery evidence.
- Three classroom modes have native guidance and optional bounded LLM advisory routing; no provider authority over marks, mastery or verified variants. Native baseline remains operational without a key. No external model connection was exercised.
- Timed indexed question/paper rehearsal captures working before feedback, uses native marking after submission, and does not manufacture a complete-paper mark. No high-stakes exam certification.
- Sketch evidence (handwriting, graph, board) is saved locally. These are functional native drawing tools based on the approved skeleton's canvas, not an assertion that the separate historical MethodHandwriting V1, MethoGraph V1.1 or MethoBoard assets were recovered.
- Reports read real founder-local attempt counts and misconception/skill counts; research tabs link to nine committed synthetic studies. The workbench runs the existing MM-IE-03A sensitivity implementation on fixed synthetic scenarios with explicit learner vs school weighting. Sensitivity bounds are not confidence intervals. No efficacy or population claim, no promotion of a research statistical method.
- Isolated SQLite journals support research requests, communication drafts, tutor recruitment review, parent booking, lesson scheduling, subscription drafts and drawing evidence. No external payments, hiring, messages, cloud meeting or multi-user access: these require separately authorized services, infrastructure and privacy controls. Founder-only operation is loopback + same-origin guarded.

## Verification
- 209/209 expanded native/transport tests passed locally, including five V7 HTTP contracts. The first Windows browser CI stopped before executing tests due to missing tutor import path. After correcting the bootstrap, all five HTTP tests passed in Windows CI. Browser tests then stopped at a CSP-incompatible Playwright polling helper; the helper now waits on DOM locators without weakening the CSP, and browser acceptance is rerunning. The third browser run passed the research/recruitment and timed-session journeys, but the classroom correct-answer check returned 0/2 despite the same direct API case returning 2/2. A subsequent instrumented browser run isolated MathQuill export corruption to the explicit separator (x=-5extorx=2). The keyboard adapter now represents the explicit OR key/word using the existing MathQuill escaped spacing command rather than a text block, preserves token boundaries and blocks interaction until the iframe has restored its working. The browser test exercises the actual OR key as well as restored working; exact correct-answer browser verification is required on rerun. The pre-existing synthetic research job on Windows failed at collection on the Unix-only resource module. Only that research job is moved to Ubuntu using supported Python 3.11 (the pinned patch was unavailable); the Windows protected product regression and fixture gates remain unchanged. The complete selected synthetic research suite passed 113/113 locally and on GitHub after the Linux/Python correction.
- Protected output comparison against the archived pre-remediation reference: marking 1,097/1,097, answer matching 31/31, diagnosis 38/38 — **1,166 identical**. No protected native files were changed.
- Browser acceptance journeys are executable in `tests_browser/test_v7_browser.py`: 3 classrooms, real keyboard-submit event, desktop/tablet/mobile widths, research and recruitment, timed examination. Local Playwright executable launch failed because this environment's Chromium target was absent; browser CI is mandatory and no browser pass is claimed. The separate V7 CI workflow installs Chromium and executes the API + browser tests at the exact revision.
- Existing protected product regression and authorization gate remain in force; no merge to master or public deployment is authorized by this work.

## Start on the founder's Windows PC

Close the earlier founder server (Ctrl+C). In your existing clean detached founder worktree:

```powershell
Set-Location "$HOME\Desktop\MethodMarker-Founder"
git status --short
git fetch origin
git switch --detach origin/research/mm-critical-delivery
& "$HOME\Desktop\Matric-Maths-Exam-Intelligence\.venv\Scripts\python.exe" scripts/run_founder_preview.py --v7
```

Do not switch if there are unsaved changes; preserve them first. The original virtual environment is used to avoid the earlier missing-pandas fault. If it does not exist, create a project virtual environment and install `-e . -r requirements-analytics.txt`. Open **http://127.0.0.1:8779/**. Founder data is isolated from production stores. To rehearse synthetic LLM-enabled coaching separately, stop and restart with `--v7 --llm --research-llm` and a fresh private token entered in the hidden terminal prompt; no real learner data. Premium/billed providers require explicit flags and approval.

## Codex design/tooling continuation
The approved HTML and keyboard are source-of-truth assets, not a fresh design brief. The repository regression-testing skill guided fixture preservation. The named local Test skill, GSAP skills, ThreeUI.co skill and Google Modern Web Guidance were not installed or readable in this execution environment. Do not claim to have executed them. In the founder's existing Codex/VS Code workspace, inspect installed skills (including `$HOME\.codex\skills`) and read their SKILL.md. Google Modern Web Guidance: user supplied `npx modern-web-guidance@latest install`; official GSAP skill distribution: `npx skills add https://github.com/greensock/gsap-skills`. Use the already installed user-approved versions if available; do not guess the ThreeUI skill URL. Keep motion reduced when requested; no changes to the approved visual identity or native engine without approval. Run the submitted browser suite before extending the UI, then manually check 2024 and 2025 each paper, source drawings, keyboard and intervention feedback.

## Acceptance state
Implementation and protected fixture checks do not equal founder approval. Browser acceptance, source mapping reconciliation, exact auxiliary tools, real account/provider integrations, full protected regression and public readiness remain separately gated.
