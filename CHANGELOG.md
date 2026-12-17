# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-17

First public release of **Institutional Mirror**, a pre-deployment healthcare AI
governance simulator. Every entry below is traceable to a merged pull request or a
commit on `main`.

### Added

- Institutional Mirror v2: scenario-driven governance stress-test environment —
  scenario schema, stressor injector and runner, ESI (1–5) triage, cybersecurity
  stress module, Command Center UI, governance interventions, reflexive trace
  with causal replay, governance-artifact export, and Supabase run history
  (PR #3).
- Four authored synthetic ED scenarios in `vercel-app/data/scenarios/`
  (`ai-triage-drift-er-overload`, `chronic-patient-scheduling-delay`,
  `hallucinated-discharge-summary`, `security-stress-test`) (PR #3; README §1).
- Six TypeScript governance engines: `operationalTrust`, `hiddenStrain`,
  `ethicalDebt`, `governanceDrift`, `automationDrift`, `humanState` (PR #3).
- Five separate signals reported per run — PSS, PES, SSS, EIC (a count, not a
  score), STI — with a structural no-composite-grade invariant (PR #6; README §2).
- Goal-Linear-Programming comparison panel with a goal allow-list restricted to
  `PSS/PES/SSS/STI`; `EIC` and external proxies are rejected (PR #6; README §2).
- Governance Advisor/Auditor pair that cites HGR instruments as named knowledge
  with `INFERENCE`/`UNKNOWN` labels, keeping axis scores out of every score
  (commits 27398a0, d534e51, 1101f05; PR #6; README §2).
- Rich patient-floor visualisation driven by capacity inputs, DeepSeek
  patient-profile enrichment with labelled fallback profiles, and a
  survey → simulation flow (PR #1).
- Mirror governance pages: DPDP Act, NABH/CDSCO, SAHI alignment, `/abdm`
  interoperability floor, `/nabh`, with an email-OTP access gate on Mirror
  alignment work (commits 38bb508, 04a1c2f, 28473fe, 22b7c85, f457f57, 45d8615,
  40100e9, 7651a83).
- Baseline CI (pinned Node/Python checks) and Dependabot configuration (PR #7).
- Flagship README (system card, honest-AI behaviour inventory) plus
  `docs/LICENSE_AUDIT.md` recording the decision to keep CC0-1.0 (PR #8).
- Python `unittest` suites in `tests/` and Jest suites in `vercel-app/__tests__/`
  covering the engine, scenarios, determinism, and fail-closed auth (PRs #5, #6,
  #7; README §5).

### Changed

- Five-signal reconciliation: signals now flow Python → TS map → UI render with
  no TS re-derivation; signal drift retired across the display layer and locked by
  regression tests (PR #6).
- Physical capacity (patients/hr, ER/OPD beds) now drives arrival cadence and
  room beds; the previous capacity→weight nudges were removed (PRs #1, #6).
- Engine consolidation: `vercel-app/api` is the canonical engine; `engine/` and
  `streamlit/` are deprecated reference copies (PR #6; README §3).
- Scenario selector and sandbox now fetch scenarios from the API instead of
  hardcoded lists (PR #5).
- README expanded from a project overview (PR #2) to the flagship 5-block
  standard (PR #8).

### Fixed

- Degenerate default run: the admission pipeline was gated behind a 60-tick
  secondary-triage threshold spanning the entire default 5-minute run, so default
  runs admitted nobody; threshold lowered to 12 ticks (PR #6).
- PSS escalation bonus capped and RED breach floors set below "Excellent", so
  breaches can no longer be masked (PR #6).
- Staff-stress narrative corrected to its real drivers (PR #6).
- Seven code-review fixes: 25 s AbortController timeout on the Python fetch,
  ownership guard on `softDeleteRun`, `JSON.parse` guards, type-import
  deduplication (PR #5).
- Fail-closed access: ungated run writers closed and empty admin secrets treated
  as unauthorized (commit b69368e); handler exception text no longer leaked to
  clients and DeepSeek spend skipped on history reopen (commit 9180f88).
- DeepSeek model name corrected `deepseek-v4-flash` → `deepseek-chat`
  (commit edcdad7).
- Mirror persistence claims and ownership aligned; mobile controls improved;
  safety signals grounded in ESI events (commits 9004924, 4d00d86, 9b5b32c).
