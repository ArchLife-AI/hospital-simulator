**Institutional Mirror** is a pre-deployment healthcare AI governance simulator — **not clinical decision support and not patient-record software.** It runs *synthetic* emergency-department scenarios so an institution can rehearse governance decisions before any AI touches a real patient.

- **Live:** <https://mirror.archlife.in> (HTTP 200 and page title "Institutional Mirror | ArchLife" checked 2026-12-17; `sandbox-v2.archlife.in` redirects here per `vercel-app/middleware.ts`)
- **Licence:** SPDX `CC0-1.0` (see `LICENSE`; the owner reviewed and kept CC0-1.0 — recorded in `docs/LICENSE_AUDIT.md`)

> ⚠️ **Never use it on real patients, and never enter real PHI/PII.** All simulated patients are synthetic. Outputs are for private institutional rehearsal, not for treating, triaging, ranking or accrediting anyone.

---

## 1. System card

Laid out in the style of a NIST AI RMF system card (Map / Measure / Manage fields). This is a documentation layout, **not a claim of NIST conformance or certification.**

| Field | Statement |
|---|---|
| **Intended use** | Private, pre-deployment rehearsal: an institution simulates ED patient flow and AI-governance stressors (see `vercel-app/data/scenarios/`: AI triage drift under ER overload, chronic-patient scheduling delay, hallucinated discharge summary, security stress test) and inspects the strain and ethical-debt signals that throughput metrics hide. |
| **Out-of-scope boundary** | Not clinical decision support; not a patient record; not a public scoreboard. Outputs must not be used as an accreditation, funding, ranking or staff-penalty metric (Goodhart boundary, §2). Simulator output does not predict reality (the run API returns the `_disclaimer`: *"This is a scenario-based governance simulation. It does not predict reality."*). |
| **Data provenance** | Scenarios are four **authored** synthetic JSON configs (`vercel-app/data/scenarios/`, loaded by `lib/scenarios/registry.ts`); `/api/run-scenario` selects one by ID and passes its seed to the Python engine, which produces **seeded synthetic patient flow**. Optional LLM enrichment (DeepSeek) writes synthetic profile/report text; when unavailable, labelled fallback profiles are used. The HGR citation pack is a vendored reference list, not patient data. Simulation inputs are synthetic and **real patient data must not be entered**; this README does not certify the whole repository (test fixtures include email-style identifiers, and some archives/PDFs have not been inspected — see `docs/LICENSE_AUDIT.md`). |
| **Refusal and failure policy** | See §4: a refusal-to-act evaluator exists but is **demo/test-only capability, not runtime protection**; the live paths degrade to explicit "unavailable"/fallback results rather than invent output, and auth/writer routes fail closed. |
| **Evaluation method** | Unit, invariant and replay tests (Python `unittest` in `tests/`; Jest in `vercel-app/__tests__/`). These check structural guarantees (no composite score, GLP goal allow-list, axis exclusion, determinism, fail-closed auth). **No checked-in evaluation result exists, and no accuracy, sensitivity or clinical-validity figures are claimed.** |

## 2. Signals, Goodhart boundary and HGR instruments

Institutional Mirror reports **five separate signals — never one grade.** Names follow `vercel-app/lib/domain/signals.ts`; Python report keys are in the right-hand column.

| Signal | Name in `signals.ts` | Python key | Kind |
|---|---|---|---|
| PSS | Patient Safety Signal | `patient_safety_score` | 0–100 score |
| PES | Patient Experience Signal | `patient_experience_score` | 0–100 score |
| SSS | Staff Stress Signal | `staff_stress_score` | 0–100 score |
| EIC | Ethics Intervention Count | `ethics_intervention_count` | **count**, not a score |
| STI | System Throughput Index | `system_throughput_index` | 0–100 score (simulated ED room-flow) |

### Goodhart's Law ontological boundary

> *"When a measure becomes a target, it ceases to be a good measure."*

If Ethical Debt or any Mirror output were used as an accreditation, funding or staff-penalty KPI, institutions would learn to hide harm instead of fixing it. The repo therefore treats this as a **boundary, not a footnote**: the Mirror is a diagnostic sandbox, not a performance-ranking tool, optimizer or justification engine for austerity (`docs/ONTOLOGICAL_BOUNDARIES.md`). CC0 imposes no such use restriction, so the boundary rests on what the code *does* enforce:

| Guard | Where | What it does |
|---|---|---|
| No composite grade | `tests/test_no_composite_invariant.py`, `vercel-app/__tests__/ui/noCompositeHeadline.test.ts` | Asserts the five signals reach reports separately and no composite "institutional efficacy"/grade appears in report payloads or UI headlines (RULE-A1). |
| GLP goal allow-list | `vercel-app/api/run_simulation.py` (`GLP_ALLOCATION_GOALS`, `_assert_glp_goals_allowed`), `tests/test_glp_objective_guard.py` | The Goal-Linear-Programming comparison accepts exactly `PSS, PES, SSS, STI`. `EIC` and external proxies (PIB consult counts, NABH M3, BODH, SUGAM-800, NHCX TAT, CERT-In, licence/grant counts) raise `ValueError`. |
| `objective_value` is not a grade | `run_simulation.py`, `vercel-app/app/results/page.tsx` | Documented as a solver deviation scalar and rendered only as a table of under/over-achievement deviations, never as a run score. |

### HGR instruments (as knowledge, not scores)

HGR instruments appear as *named citations* in the governance advisor/auditor pair; their axis ordinals are kept out of every score.

- **Citation pack:** `vercel-app/lib/governance-pair/hgr-citation-pack.json` — 22 instruments (19 `INFERENCE`, 3 `UNKNOWN`), surfaced through `citations.ts`. Axis A/B scores are omitted from the pack.
- **Axis firewall:** `HGR_AXIS_SCORE_KEYS` (`axis_a`, `axis_b`, `regulatory_significance`, `trajectory_significance`, …) are stripped from the score dict before the GLP model is built; `tests/test_glp_objective_guard.py` asserts the source never adds them as goals; `payloadHasAxisScores()` and `vercel-app/__tests__/governance-pair/{citations,honestyLabels,productPath}.test.ts` assert axis scores and `objective_value` never appear in the pair output.
- **UI label:** the results page reads *"Citations (HGR instruments as knowledge, not scores)"*.

## 3. Architecture and repository map

```mermaid
flowchart LR
    UI["Next.js UI<br/>vercel-app/app: results, governance,<br/>sandbox, inspector, report, export"] --> RS["POST /api/run-scenario<br/>app/api/run-scenario/route.ts"]
    RS --> PY["Python engine<br/>vercel-app/api/run_simulation.py<br/>base report: seeded event-sourced sim"]
    PY --> BASE["Base report<br/>PSS · PES · SSS · EIC · STI + GLP comparison"]
    BASE --> SR["TS scenario runner + stressor injector<br/>lib/scenarios/"]
    SR --> ENG["Governance engines (lib/engines)<br/>operationalTrust · hiddenStrain · ethicalDebt<br/>governanceDrift · automationDrift · humanState"]
    ENG --> OUT["Run payload<br/>five_signals · governance_timeline<br/>reflective_insights"]
    SCN["Scenario config<br/>name · description · AI systems"] --> PAIR["Governance pair (lib/governance-pair)<br/>Advisor then Auditor + HGR citations"]
    PAIR --> OUT
    OUT --> UI
    OUT --> DB[("Supabase<br/>run history")]
    UI -. "after OTP session" .-> LLM["DeepSeek routes<br/>patient-profiles, generate-report<br/>(fallback on provider error)"]
    STM["Streamlit viewer streamlit/complete_ui.py<br/>runs its own engine copy"] -. separate path .- UI
```

| Path | Role |
|---|---|
| `vercel-app/` | **Deployed app.** Next.js 14 (App Router, TypeScript, Tailwind); Python serverless engine in `vercel-app/api/` (`maxDuration` 30 s, `vercel.json`); Jest tests in `__tests__/`. |
| `engine/` | Earlier Python engine modules. `tests/` import from `vercel-app/api` and describe `engine/` and `streamlit/` as deprecated copies; four files (`event_sourced_engine`, `integrated_engine`, `playback_engine`, `scoring_engine`) differ from the deployed copy. Treat as reference. |
| `streamlit/` | Standalone Streamlit visualiser with its own engine copy and playback layer (`complete_ui.py` instantiates and runs the simulation itself). It is not fed by the deployed signals. |
| `tests/` | Python `unittest` suites: clinical grounding, capacity/admissions, PSS breach floor, no-composite invariant, GLP objective guard, phase-1 reflective state, stress test. |
| `docs/` | Ontological boundaries, goal, terminology, systems ontology, keystones, research notes. |
| `schemas/`, `scripts/` | Strain-snapshot schema + synthetic example, and the deterministic clinic-day replay (§6). `engine/snapshot_loader.py` is the loader. |

## 4. Honest-AI behaviours (what is actually wired)

Only behaviours present in this repo are listed, with their limits.

- **Refusal-to-act is demo/test capability, not runtime protection.** `RefusalEvaluator.should_refuse` (`engine/moral_reckoning.py`; identical copy in `vercel-app/api/`) implements four checks: conflicting signals, insufficient data, policy ambiguity, harm threshold. Within this repo it is called only from `engine/demo_moral_reckoning.py` and `tests/stress_test.py`. The deployed run path does not invoke it; it only reads refusal-event summaries.
- **It cites, and labels what it doesn't know.** Governance-pair output carries instrument citations marked `INFERENCE` or `UNKNOWN`; `honestyLabels.test.ts` checks that plans do not invent mandates (e.g. a BODH or NHRP mandate).
- **It degrades instead of fabricating.** If the GLP solver or PyGuLP is missing or not optimal, the run returns `status: "unavailable"` with a reason (`_glp_unavailable`). If DeepSeek enrichment fails, `patient-profiles` returns labelled fallback profiles (`source: fallback_*`, note *"Fallback profile — DeepSeek enrichment unavailable."*) and `generate-report` falls back on provider errors.
- **It fails closed on access.** DeepSeek routes and feedback return 401 without an OTP session; empty admin secrets are treated as unauthorized; the feedback route returns 503 when service keys are missing (`vercel-app/__tests__/auth/failClosedWriters.test.ts`). (The 503 test covers feedback only.)
- **Determinism is scoped.** Seeded simulation outputs and stressor replay with fixed inputs are repeatable (`tests/test_clinical_grounding.py`, `vercel-app/__tests__/scenarios/determinism.test.ts`). LLM enrichment is **excluded** and is not deterministic.

## 5. Run it and check it

Run everything from the repository root unless a `cd` is shown. Versions below were the ones actually exercised (Node 20.20 / npm 10.9 and Node 26.12 / npm 11.20; Python 3.15 with `pulp==4.3.1`); no other versions were tested and none are pinned in the repo.

**Tests (no CI result is checked in; run locally):**

```bash
# Python — PuLP only. The GLP comparison also needs PyGuLP's `glp` package, which is not in
# requirements.txt; without it the GLP panel reports status "unavailable".
python3 -m venv .venv && . .venv/bin/activate && pip install "pulp==4.3.1"
python -m unittest discover -s tests -p "test_*.py"

# Jest — from the repo root
cd vercel-app
npm ci                               # lockfile and ts-node 10.9.2 pin are on main (PR #7)
npm test
```

`npm ci` works on `main` since PR #7 repaired the lockfile and pinned `ts-node` 10.9.2 (needed by `jest.config.ts`). Verified on current `main` with Node 20.20 / npm 10.9: `npm ci` then `npm test` passed (22 suites, 155 tests). This README does not change `package.json` or the lockfile.

**Run the app:**

```bash
cd vercel-app
cp .env.example .env.local   # fill in your own values; never commit .env*
npm run dev                  # serves the UI only
```

`next dev` does **not** serve the Python function. For end-to-end simulation use a Vercel runtime (`vercel dev`) or set `NEXT_PUBLIC_BASE_URL` to a deployment you control that serves `/api/run_simulation` (see `getBaseUrl()` in `app/api/run-scenario/route.ts`). OTP login needs the Supabase/OTP variables described in `.env.example`. `DEEPSEEK_API_KEY` is **optional**: the two DeepSeek routes read it, it is absent from `.env.example`, and the routes handle provider errors with fallbacks (behaviour with the key unset was not separately exercised). No credential values belong in this repo.

## 6. Snapshot loader and synthetic clinic-day replay

A small pipe from an **aggregate strain snapshot** into the simulator. It **consumes a `strain_snapshot.json` that was produced elsewhere; it does not connect to, read from or ingest any live clinic data**, and the replay below uses a **synthetic** example only.

| Piece | Path | What it does |
|---|---|---|
| Schema | `schemas/strain_snapshot.schema.json` | JSON Schema (2020-12) for the snapshot. Every aggregate is either a known value with `n_known`/`n_excluded` counts or an explicit `abstained` state. `strain_index` is an unvalidated descriptive heuristic (`method.validated` is always `false`). |
| Synthetic example | `schemas/examples/strain_snapshot.synthetic.json` | Generated data only (`synthetic_only: true`; sites `syn-*`). |
| Loader | `engine/snapshot_loader.py` | Validates (stdlib-only validator, no new dependency), then maps into a scenario dict shaped like `vercel-app/data/scenarios/*.json` plus `event_sourced_engine.Event` objects the reflective engines already read. |
| Replay | `scripts/demo_clinic_day.py` | Voice -> Clinic Ops -> Lab Accountability -> Governance Report. |

Loader behaviour you can rely on (each is covered in `tests/test_snapshot_loader.py`):

- **Rejects inconsistent snapshots (never auto-corrects).** Source totals, per-type totals, per-site breakdowns and `n_known`/`n_excluded` evidence counts must agree, and `known` vs `abstained` must match `min_sample_for_aggregate`; the invariants are listed in the schema description.
- **Refuses non-synthetic input.** `synthetic_only` must be `true`; there is no override.
- **Abstention is preserved, never imputed.** If the snapshot abstained on a site's `strain_index`, no stressor or severity is derived from it and the abstention is reported.
- **Deterministic.** Same snapshot + seed gives identical output; `random.Random(seed)` is the only randomness; no clock, no network, no sleeping.
- **Derived events are illustrative.** The engine figures in the Governance Report are computed from aggregates mapped to events (`derived_from_snapshot: true`); they are not measurements. The Voice stage is scripted text, not audio or speech recognition. `beds` and maturity fields are omitted from the scenario because the snapshot does not contain them.

Run it (Python 3 standard library only, from the repository root):

```bash
python3 scripts/demo_clinic_day.py            # defaults: bundled synthetic snapshot, --seed 1005
python3 scripts/demo_clinic_day.py --snapshot path/to/other_synthetic_snapshot.json --seed 1005
python3 -m pytest -q tests/test_snapshot_loader.py
```

Expected output (byte-identical on every run; the `[mm:ss]` stamps are **simulated** time over 90 s, not wall-clock):

```text
=== Clinic-day replay (SYNTHETIC, snapshot-driven, no live data) ===
snapshot window: 2026-01-05T00:00:00.000Z -> 2026-01-06T00:00:00.000Z
seed: 1005   synthetic_only: True   strain_index validated: False

--- Stage 1/4: Voice (scripted lines, no audio, no ASR) ---
[00:00] Front desk (scripted): walk-in logged at syn-clinic-a.
[00:01] Front desk (scripted): walk-in logged at syn-clinic-a.
[00:03] Front desk (scripted): an appointment check-in at syn-clinic-a.
[00:04] Front desk (scripted): a no-show was noted at syn-clinic-a.
[00:06] Front desk (scripted): a no-show was noted at syn-clinic-a.
[00:08] Front desk (scripted): a no-show was noted at syn-clinic-a.
[00:09] Front desk (scripted): a no-show was noted at syn-clinic-a.
[00:11] Front desk (scripted): a cancellation was noted at syn-clinic-a.
[00:12] Front desk (scripted): a recall contact was logged at syn-clinic-a.
[00:14] Front desk (scripted): a recall contact was logged at syn-clinic-a.
[00:16] Front desk (scripted): a walk-in has arrived at syn-clinic-b.
[00:17] Front desk (scripted): a walk-in has arrived at syn-clinic-b.
[00:19] Front desk (scripted): a no-show was noted at syn-clinic-b.
[00:20] Front desk (scripted): a no-show was noted at syn-clinic-b.

--- Stage 2/4: Clinic Ops ---
[00:22] syn-clinic-a: wait_minutes_mean = 31.7 (n_known=6, n_excluded=4)
        syn-clinic-a: strain signals = 7, strain_index = 67.9 (n_known=7, n_excluded=0)
[00:33] syn-clinic-b: wait_minutes_mean = 21.75 (n_known=4, n_excluded=0)
        syn-clinic-b: strain signals = 2, strain_index = ABSTAINED: insufficient_sample (n_known=1, n_excluded=1)
overall strain_index = 59.4 (n_known=8, n_excluded=1)

--- Stage 3/4: Lab Accountability ---
[00:45] syn-lab-1: SLA met=6 breached=3 unresolved=1 (unresolved is neither met nor breached)
        syn-lab-1: sla_met_rate = 0.667 (n_known=9, n_excluded=1)

--- Stage 4/4: Governance Report ---
[01:07] Events derived from snapshot aggregates: 24 (mapped scenario stressors: 1)
        Simulator-derived (illustrative, aggregate-based; not measured):
          hidden_strain.latent_stress     = 0.255
          hidden_strain.unresolved_pressure = 0.064
          governance.governance_drift     = 0.145
          governance.escalation_congestion = 0.000
        Unknown/abstained reading share in source: 0.337
        Abstentions carried through (nothing imputed): 1
          - syn-clinic-b: strain.strain_index

Boundary: synthetic snapshot produced elsewhere; not live clinic data; not clinical decision support; not a ranking of any site or person.
[01:30] replay complete (90 simulated seconds, 0 real seconds waited)
```

This is a non-clinical governance rehearsal. The numbers describe a synthetic file, not any real clinic, and are not validated against any outcome.

## Licence

`CC0-1.0`. Third-party packages and vendored skill files under `vercel-app/.agents` and `vercel-app/.claude` keep their own licences.
