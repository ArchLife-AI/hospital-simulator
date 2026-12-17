#!/usr/bin/env python3
"""
Deterministic 90-second SYNTHETIC replay of one clinic day.

    Voice -> Clinic Ops -> Lab Accountability -> Governance Report

Input is a synthetic strain snapshot that was produced elsewhere (default:
schemas/examples/strain_snapshot.synthetic.json). This script does NOT connect to
any clinic, service or network, reads no clock, and never sleeps. The "90 seconds"
is SIMULATED time printed as [mm:ss] stamps: four stages of 22.5 s each.

    python3 scripts/demo_clinic_day.py [--snapshot PATH] [--seed N]

Non-clinical governance rehearsal. Nothing here diagnoses, ranks or scores a person.
"""

import argparse
import os
import random
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "engine"))

from reflective_state import generate_reflective_snapshot  # noqa: E402
from snapshot_loader import DEFAULT_SEED, load_snapshot  # noqa: E402

DEFAULT_SNAPSHOT = os.path.join(ROOT, "schemas", "examples", "strain_snapshot.synthetic.json")
TOTAL_SECONDS = 90
STAGE_SECONDS = TOTAL_SECONDS / 4

VOICE_LINES = {
    "walk_in": [
        "Front desk (scripted): a walk-in has arrived at {site}.",
        "Front desk (scripted): walk-in logged at {site}.",
    ],
    "booked_checkin": [
        "Front desk (scripted): booked check-in recorded at {site}.",
        "Front desk (scripted): an appointment check-in at {site}.",
    ],
    "no_show": ["Front desk (scripted): a no-show was noted at {site}."],
    "cancellation": ["Front desk (scripted): a cancellation was noted at {site}."],
    "recall_contact": ["Front desk (scripted): a recall contact was logged at {site}."],
}


def stamp(stage: int, step: int, steps: int) -> str:
    """Simulated [mm:ss] stamp. Pure arithmetic - no clock."""
    t = int(stage * STAGE_SECONDS + (step / max(steps, 1)) * STAGE_SECONDS)
    return f"[{t // 60:02d}:{t % 60:02d}]"


def fmt(agg: dict) -> str:
    if agg["state"] == "known":
        return f"{agg['value']} (n_known={agg['n_known']}, n_excluded={agg['n_excluded']})"
    return f"ABSTAINED: {agg['reason']} (n_known={agg['n_known']}, n_excluded={agg['n_excluded']})"


def run(snapshot_path: str, seed: int, out=print) -> None:
    import json

    with open(snapshot_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    loaded = load_snapshot(snapshot, seed=seed)  # validates; refuses non-synthetic
    rng = random.Random(seed)
    sites = snapshot["sites"]

    out("=== Clinic-day replay (SYNTHETIC, snapshot-driven, no live data) ===")
    out(f"snapshot window: {snapshot['window']['start']} -> {snapshot['window']['end']}")
    out(f"seed: {seed}   synthetic_only: {snapshot['synthetic_only']}   "
        f"strain_index validated: {snapshot['method']['validated']}")

    # --- Stage 1: Voice -------------------------------------------------
    out("")
    out("--- Stage 1/4: Voice (scripted lines, no audio, no ASR) ---")
    lines = []
    for site in sites:
        for kind, count in site["intake"]["by_kind"].items():
            for _ in range(count):
                lines.append(rng.choice(VOICE_LINES[kind]).format(site=site["site_ref"]))
    for i, line in enumerate(lines):
        out(f"{stamp(0, i, len(lines))} {line}")

    # --- Stage 2: Clinic Ops -------------------------------------------
    out("")
    out("--- Stage 2/4: Clinic Ops ---")
    ops = [s for s in sites if s["intake"]["event_count"] or s["strain"]["signal_count"]]
    for i, site in enumerate(ops):
        out(f"{stamp(1, i, len(ops))} {site['site_ref']}: "
            f"wait_minutes_mean = {fmt(site['intake']['wait_minutes_mean'])}")
        out(f"{' ' * 7} {site['site_ref']}: strain signals = {site['strain']['signal_count']}, "
            f"strain_index = {fmt(site['strain']['strain_index'])}")
    out(f"overall strain_index = {fmt(snapshot['overall']['strain_index'])}")

    # --- Stage 3: Lab Accountability -----------------------------------
    out("")
    out("--- Stage 3/4: Lab Accountability ---")
    labs = [s for s in sites if s["lab"]["event_count"]]
    for i, site in enumerate(labs):
        lab = site["lab"]
        out(f"{stamp(2, i, len(labs))} {site['site_ref']}: SLA met={lab['sla_checks_met']} "
            f"breached={lab['sla_checks_breached']} unresolved={lab['sla_checks_unresolved']} "
            "(unresolved is neither met nor breached)")
        out(f"{' ' * 7} {site['site_ref']}: sla_met_rate = {fmt(lab['sla_met_rate'])}")

    # --- Stage 4: Governance Report ------------------------------------
    out("")
    out("--- Stage 4/4: Governance Report ---")
    reflective = generate_reflective_snapshot(loaded.events)
    gov = reflective.governance_state
    hs = reflective.hidden_strain_state
    t = stamp(3, 0, 1)
    out(f"{t} Events derived from snapshot aggregates: {len(loaded.events)} "
        f"(mapped scenario stressors: {len(loaded.scenario['stressors'])})")
    out(f"{' ' * 7} Simulator-derived (illustrative, aggregate-based; not measured):")
    out(f"{' ' * 7}   hidden_strain.latent_stress     = {hs.latent_stress:.3f}")
    out(f"{' ' * 7}   hidden_strain.unresolved_pressure = {hs.unresolved_pressure:.3f}")
    out(f"{' ' * 7}   governance.governance_drift     = {gov.governance_drift:.3f}")
    out(f"{' ' * 7}   governance.escalation_congestion = {gov.escalation_congestion:.3f}")
    share = snapshot["overall"]["unknown_reading_share"]
    out(f"{' ' * 7} Unknown/abstained reading share in source: {share}")
    out(f"{' ' * 7} Abstentions carried through (nothing imputed): {len(loaded.abstentions)}")
    for item in loaded.abstentions:
        out(f"{' ' * 7}   - {item['site_ref']}: {item['field']}")
    out("")
    out("Boundary: synthetic snapshot produced elsewhere; not live clinic data; not clinical "
        "decision support; not a ranking of any site or person.")
    out(f"[01:30] replay complete ({TOTAL_SECONDS} simulated seconds, 0 real seconds waited)")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--snapshot", default=DEFAULT_SNAPSHOT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args(argv)
    run(args.snapshot, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
