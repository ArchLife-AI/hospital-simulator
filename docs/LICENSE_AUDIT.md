# Licence audit note (for human decision)

Status: **recommendation only. `LICENSE` is unchanged and nothing here takes effect without maintainer approval.**

## Current state

- `LICENSE` is **CC0 1.0 Universal** (public-domain dedication).
- `README.md` previously did not state the licence; it now points to `LICENSE`.

## Observations (from the repository tree)

1. **CC0 grants no patent licence and no attribution.** Anyone may fork and commercialise the engine, including repackaging the five-signal outputs as a ranking or KPI — the exact use the Goodhart boundary (`docs/ONTOLOGICAL_BOUNDARIES.md`) forbids. CC0 cannot restrict that; a licence cannot enforce an ethical boundary, though some (see options) can add a patent grant or use conditions.
2. **CC0 is a data/content dedication, not a software licence.** Creative Commons itself advises against using CC licences for software; OSI-approved licences (e.g. Apache-2.0) are the usual choice for code.
3. **PyGuLP (`glp` package, KCDH / AIDE Lab, IIT Bombay)** is imported by `vercel-app/api/run_simulation.py` but is **not listed** in `vercel-app/requirements.txt`. Its licence and redistribution terms were not verified here and should be confirmed before any relicensing.
4. **Vendored third-party files:** `vercel-app/.agents/skills/**` and `vercel-app/.claude/skills/**` (Supabase skill files; the checked `SKILL.md` declares `license: MIT`). These are not covered by the repo's CC0 dedication.
5. **Binary artefacts of unclear provenance:** `vercel-app/hospstim archive.zip`, `artifacts/files (2).zip`, `artifacts/Hosp orchestra project 2.pdf`, `streamlit/ENGINEER IMPLEMENTATION DOC.pdf`. Their authorship and licence were not inspected; confirm they contain no third-party or non-public material before any public release.
6. **Dependencies:** npm and Python dependencies keep their own licences; no dependency licence scan has been run.

## Options

| Option | Fits when | Trade-off |
|---|---|---|
| **Keep CC0-1.0** | Maximum reuse; the goal is a public-good teaching/research artefact. | No patent grant, no protection against misuse as a ranking metric, not software-idiomatic. |
| **Apache-2.0 for future commits** (**recommended**) | You want a conventional OSI software licence with an explicit patent grant and attribution/NOTICE, while staying open. | Mixed-licence history unless prior contributors agree; CC0 material already published stays CC0. Needs a clear "from commit X onward" statement. |
| **Source-available (e.g. BUSL-1.1 or a custom use-restricted licence)** | You want to restrict commercial or punitive-metric use. | Not OSI open source; may deter academic/institutional adoption; custom terms need legal review. |

## Suggested next steps (human-owned)

1. Decide the option above.
2. Confirm the `glp`/PyGuLP licence and the provenance of the binary artefacts (items 3 and 5).
3. If switching, add a new `LICENSE` and a `NOTICE`/README statement in a *separate* PR so history stays unambiguous.
