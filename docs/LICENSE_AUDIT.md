# Licence audit note

Status: **Owner decision: CC0-1.0 is retained. `LICENSE` is unchanged.** The analysis below is kept as a record; the Apache-2.0 / source-available options were considered and not adopted.

## Current state

- `LICENSE` is **CC0 1.0 Universal** (public-domain dedication).
- `README.md` previously did not state the licence; it now points to `LICENSE`.

## Observations (from the repository tree)

1. **CC0 grants no patent licence and has no attribution requirement.** Anyone may fork and commercialise the engine, including repackaging the five-signal outputs as a ranking or KPI — the use the Goodhart boundary (`docs/ONTOLOGICAL_BOUNDARIES.md`) warns against. Under CC0 that boundary is a request, not a term: CC0 imposes no use conditions. (A use-restricted source-available licence, option 3 below, could add conditions, at the cost of not being open source.)
2. **CC0 is not the usual choice for software.** Creative Commons' FAQ advises against its licences for software, but separately notes that CC0 is acceptable for dedicating software to the public domain; the general advice is aimed at the CC-BY/SA family. In jurisdictions where a public-domain dedication is not effective, CC0's fallback licence applies. An OSI-approved licence such as Apache-2.0 is the conventional alternative. (Based on general knowledge of Creative Commons guidance, not re-checked against the live FAQ; verify before relying on it.)
3. **PyGuLP (`glp` package, KCDH / AIDE Lab, IIT Bombay)** is imported by `vercel-app/api/run_simulation.py` but is **not listed** in `vercel-app/requirements.txt`. Its licence and redistribution terms were not verified here and should be confirmed before any relicensing.
4. **Vendored third-party files:** `vercel-app/.agents/skills/**` and `vercel-app/.claude/skills/**` (Supabase skill files; the checked `SKILL.md` declares `license: MIT`). These are not covered by the repo's CC0 dedication.
5. **Binary artefacts of unclear provenance:** `vercel-app/hospstim archive.zip`, `artifacts/files (2).zip`, `artifacts/Hosp orchestra project 2.pdf`, `streamlit/ENGINEER IMPLEMENTATION DOC.pdf`. Their authorship and licence were not inspected; confirm they contain no third-party or non-public material before any public release.
6. **Dependencies:** npm and Python dependencies keep their own licences; no dependency licence scan has been run.

## Options

| Option | Fits when | Trade-off |
|---|---|---|
| **Keep CC0-1.0** (**chosen by the owner**) | Maximum reuse; the goal is a public-good teaching/research artefact. | No patent grant, no protection against misuse as a ranking metric, not software-idiomatic. |
| **Apache-2.0 for future commits** (was recommended; not adopted) | You want a conventional OSI software licence with an explicit patent grant and attribution/NOTICE, while staying open. | Mixed-licence history unless prior contributors agree; CC0 material already published stays CC0. Needs a clear "from commit X onward" statement. |
| **Source-available (e.g. BUSL-1.1 or a custom use-restricted licence)** | You want to restrict commercial or punitive-metric use. | Not OSI open source; may deter academic/institutional adoption; custom terms need legal review. |

## Follow-ups that remain open

1. Confirm the `glp`/PyGuLP licence and the provenance of the binary artefacts (items 3 and 5); these matter regardless of the repo licence.
2. Related: PR #4 (Institutional Mirror v2) was closed by the owner as superseded by #3/#5/#6.
