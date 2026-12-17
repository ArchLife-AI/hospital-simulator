**Institutional Mirror** is a pre-deployment healthcare AI governance simulator — **not clinical decision support and not patient-record software.** It runs *synthetic* emergency-department scenarios so an institution can rehearse governance decisions before any AI touches a real patient.

> ⚠️ **Never use it on real patients, and never feed it real PHI/PII.** All simulated patients are synthetic. Outputs are for private institutional rehearsal, not for treating, triaging, ranking or accrediting anyone.

---

## 1. Problem and boundary

Throughput dashboards hide the cost of operating under strain: harm that was forced by capacity, value drift between declared and observed behaviour, and quiet automation creep. Institutional Mirror simulates ED patient flow and surfaces those costs as **five separate signals** — never one grade.

| Signal | Meaning | Kind |
|---|---|---|
| PSS | Patient Safety Score | 0–100 score |
| PES | Patient Experience Score | 0–100 score |
| SSS | Staff Stress Score | 0–100 score |
| EIC | Ethics Intervention Count | **count**, not a score |
| STI | System Throughput Index (simulated ED room-flow) | 0–100 score |

(Source of truth: `vercel-app/lib/domain/signals.ts`; Python keys such as `patient_safety_score` appear in `tests/test_no_composite_invariant.py`.)

### Goodhart's Law ontological boundary

> *"When a measure becomes a target, it ceases to be a good measure."*

If Ethical Debt or any Mirror output were used as an accreditation, funding or staff-penalty KPI, institutions would learn to hide harm instead of fixing it. So the repo treats this as a **boundary, not a footnote**: the Mirror is a diagnostic sandbox and its outputs are **not** to be used as a punitive or regulatory metric (`docs/ONTOLOGICAL_BOUNDARIES.md`: *not* a performance-ranking tool, *not* an optimizer, *not* a justification engine for austerity).

Where that boundary is actually enforced in code and tests:

| Guard | Where | What it does |
|---|---|---|
| No composite grade | `tests/test_no_composite_invariant.py`, `vercel-app/__tests__/ui/noCompositeHeadline.test.ts` | Asserts the five signals reach reports separately and no composite "institutional efficacy"/grade appears in report payloads or UI headlines (RULE-A1). |
| GLP goal allow-list | `vercel-app/api/run_simulation.py` (`GLP_ALLOCATION_GOALS`, `_assert_glp_goals_allowed`), `tests/test_glp_objective_guard.py` | The Goal-Linear-Programming comparison accepts exactly `PSS, PES, SSS, STI`. `EIC` and external proxies (PIB consult counts, NABH M3, BODH, SUGAM-800, NHCX TAT, CERT-In, licence/grant counts) raise `ValueError`. |
| `objective_value` is not a grade | `run_simulation.py`, `results/page.tsx` | Documented and rendered as a table of under/over-achievement deviations only; never as a run score. |

### HGR instruments (as knowledge, not scores)

HGR instruments are cited as *named references* in the governance advisor/auditor pair; their axis ordinals are deliberately kept out of every score.

- **Citation pack:** `vercel-app/lib/governance-pair/hgr-citation-pack.json` — 22 instruments (19 labelled `INFERENCE`, 3 labelled `UNKNOWN`), surfaced via `citations.ts`. Axis A/B scores are omitted from the pack.
- **Axis firewall:** `HGR_AXIS_SCORE_KEYS` (`axis_a`, `axis_b`, `regulatory_significance`, `trajectory_significance`, …) are stripped from the score dict before the GLP model is built, and `tests/test_glp_objective_guard.py` asserts the source never adds them as goals. `payloadHasAxisScores()` plus `vercel-app/__tests__/governance-pair/{citations,honestyLabels,productPath}.test.ts` assert axis scores and `objective_value` never appear in the pair output.
- **UI label:** the results page shows *"Citations (HGR instruments as knowledge, not scores)"*.

## 2. Architecture

```mermaid
flowchart LR
    U["User (OTP-gated)"] --> UI["Next.js UI<br/>vercel-app/app: home, survey, results,<br/>governance, sandbox, inspector, report, export"]
    UI --> SC["/api/run-scenario<br/>TS scenario runner + injector"]
    SC --> PY["Python engine<br/>vercel-app/api/run_simulation.py<br/>event-sourced sim, scoring, moral reckoning"]
    PY --> SIG["Five separate signals<br/>PSS · PES · SSS · EIC · STI"]
    PY --> GLP["PyGuLP/GLP comparison<br/>goals PSS/PES/SSS/STI only"]
    SIG --> ENG["TS governance engines<br/>operationalTrust · hiddenStrain · ethicalDebt<br/>governanceDrift · automationDrift · humanState"]
    ENG --> PAIR["Governance pair<br/>Advisor then Auditor + HGR citations"]
    PAIR --> UI
    UI -. optional enrichment .-> LLM["DeepSeek<br/>profiles and reports, fallback on failure"]
    UI --> DB[("Supabase<br/>run history, access allow-list")]
    SIG -. read-only .-> ST["Streamlit viewer<br/>streamlit/complete_ui.py"]
```

Request flow as implemented: the Next.js route `vercel-app/app/api/run-scenario/route.ts` calls the Python function at `/api/run_simulation` (30 s max, `vercel.json`) for the base report, then applies the scenario in TypeScript (`lib/scenarios/`).

## 3. What is honest about it (and where to verify)

Only behaviours present in this repo are listed.

- **It can refuse.** `engine/moral_reckoning.py` defines `RefusalEvaluator`/`RefusalToAct`: it refuses on conflicting signals, insufficient data, policy ambiguity, or a harm threshold, sets `requires_human=True` and offers alternatives instead of acting.
- **It cites, and labels what it doesn't know.** Governance pair output carries instrument citations; the pack marks claims `INFERENCE` or `UNKNOWN`, and `honestyLabels.test.ts` checks that plans don't claim unverified mandates (e.g. a BODH or NHRP "mandate" is not invented).
- **It degrades instead of fabricating.** If the GLP solver is unavailable or not optimal, the run returns an explicit "unavailable" result (`_glp_unavailable`) rather than a made-up optimum. If DeepSeek enrichment fails, `/api/patient-profiles` returns labelled fallback profiles (`source: fallback_*`, note: *"Fallback profile — DeepSeek enrichment unavailable."*) rather than a 500.
- **It fails closed.** Empty admin secrets are treated as unauthorized; DeepSeek routes and feedback require an OTP session (401) and return 503 if service keys are missing (`vercel-app/__tests__/auth/failClosedWriters.test.ts`).
- **It is deterministic.** Same seed, same result (`tests/test_clinical_grounding.py`, `vercel-app/__tests__/scenarios/determinism.test.ts`), so a governance finding can be replayed and audited.

## 4. Repository map

| Path | Role |
|---|---|
| `vercel-app/` | **Deployed app.** Next.js 14 (App Router, TypeScript, Tailwind) + Python serverless engine in `vercel-app/api/` + Jest tests in `__tests__/`. |
| `engine/` | Earlier Python engine modules. `tests/` import the engine from `vercel-app/api` (their comments call it the canonical copy and `engine/`/`streamlit/` deprecated copies); four files (`event_sourced_engine`, `integrated_engine`, `playback_engine`, `scoring_engine`) have drifted from it. Treat `engine/` as reference, not source of truth. |
| `streamlit/` | Read-only Streamlit visualiser over the playback layer (`complete_ui.py`); same deprecation caveat. |
| `tests/` | Python `unittest` suites (clinical grounding, capacity/admissions, PSS breach floor, no-composite invariant, GLP objective guard, phase-1 reflective state, stress test). |
| `docs/` | Ontological boundaries, goal, terminology, systems ontology, keystones, research notes. |

## 5. Run it and check it

```bash
# Python engine tests (needs PuLP; the GLP comparison also uses PyGuLP's `glp` package, which is not in requirements.txt)
python3 -m venv .venv && . .venv/bin/activate && pip install pulp
python -m unittest discover -s tests -p "test_*.py"

# Web app
cd vercel-app && cp .env.example .env.local   # fill in your own Supabase / DeepSeek / admin values; never commit .env*
npm install && npm test && npm run dev
```

**Verified when this README was written:** the Python suite above (46 tests) passes locally. The Jest suite and a production build were *not* re-run for this documentation change.

**Not claimed:** no accuracy, sensitivity or clinical-validity figures exist in this repo, and none are stated here. Treat simulator outputs as scenario rehearsal, not evidence about real-world performance.

## Licence

Released under **CC0 1.0 Universal** (see `LICENSE`). Third-party packages and vendored skill files under `vercel-app/.agents` / `.claude` keep their own licences.
