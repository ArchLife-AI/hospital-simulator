"""
Strain-snapshot scenario loader.

Consumes a ``strain_snapshot.json`` (validated against
``schemas/strain_snapshot.schema.json``) that was PRODUCED ELSEWHERE and maps it
into the simulator's existing structures:

* a scenario dict shaped like ``vercel-app/data/scenarios/*.json``
* a list of ``event_sourced_engine.Event`` objects that the reflective engines
  (``generate_reflective_snapshot``) already know how to read

Boundaries (enforced in code, not just documented):

* Non-clinical governance simulator. Nothing here diagnoses or ranks anyone.
* Only snapshots with ``synthetic_only == true`` are accepted. There is no
  override flag.
* Abstention is preserved. If the snapshot abstained on an aggregate, the loader
  emits no stressor/severity derived from it and records it in ``abstentions``.
  Nothing is imputed.
* The loader never reads a clock and never touches the network. Randomness (only
  used to order events inside the window) comes from ``random.Random(seed)``.

Stdlib only; the JSON-Schema subset used by the snapshot schema is validated by
the small validator below so no new dependency is needed.
"""

from __future__ import annotations

import json
import os
import random
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from event_sourced_engine import Event

SCHEMA_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "schemas", "strain_snapshot.schema.json")
)

DEFAULT_SEED = 1005
TICK_SECONDS = 5  # reflective engines treat tick = timestamp / 5


class SnapshotValidationError(ValueError):
    """The snapshot does not satisfy the schema or the loader's boundary rules."""


# ---------------------------------------------------------------------------
# Minimal JSON-Schema (2020-12 subset) validator
# ---------------------------------------------------------------------------

_DATE_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


def _type_ok(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return False


def _resolve(ref: str, root: Dict[str, Any]) -> Dict[str, Any]:
    if not ref.startswith("#/"):
        raise SnapshotValidationError(f"unsupported $ref {ref!r}")
    node: Any = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def validate_against_schema(
    value: Any, schema: Dict[str, Any], root: Optional[Dict[str, Any]] = None, path: str = "$"
) -> List[str]:
    """Return a list of human-readable violations (empty list = valid)."""
    root = root if root is not None else schema
    errors: List[str] = []

    if "$ref" in schema:
        return validate_against_schema(value, _resolve(schema["$ref"], root), root, path)

    if "oneOf" in schema:
        matches = sum(
            1 for sub in schema["oneOf"] if not validate_against_schema(value, sub, root, path)
        )
        if matches != 1:
            errors.append(f"{path}: must match exactly one oneOf branch (matched {matches})")
        return errors

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")

    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, n) for n in names):
            errors.append(f"{path}: expected type {'/'.join(names)}")
            return errors

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")

    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: does not match pattern {schema['pattern']}")
        if schema.get("format") == "date-time" and not _DATE_TIME.match(value):
            errors.append(f"{path}: not an RFC 3339 date-time")

    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property {key!r}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unexpected property {key!r}")
        for key, sub in props.items():
            if key in value:
                errors.extend(validate_against_schema(value[key], sub, root, f"{path}.{key}"))

    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errors.extend(validate_against_schema(item, schema["items"], root, f"{path}[{i}]"))

    return errors


def load_schema(path: str = SCHEMA_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _parse_ts(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _check_aggregate(
    label: str,
    agg: Dict[str, Any],
    expected_total: Optional[int],
    expected_known: Optional[int],
    min_sample: int,
) -> None:
    """Abstained <=> n_known < min_sample, and evidence counts must add up."""
    if expected_total is not None and agg["n_known"] + agg["n_excluded"] != expected_total:
        raise SnapshotValidationError(f"{label}: n_known + n_excluded != number of source readings")
    if expected_known is not None and agg["n_known"] != expected_known:
        raise SnapshotValidationError(f"{label}: n_known inconsistent with source data")
    enough = agg["n_known"] >= min_sample
    if (agg["state"] == "known") != enough:
        raise SnapshotValidationError(
            f"{label}: state {agg['state']!r} inconsistent with n_known={agg['n_known']} "
            f"and min_sample_for_aggregate={min_sample}"
        )


def validate_snapshot(snapshot: Dict[str, Any], schema: Optional[Dict[str, Any]] = None) -> None:
    """Raise SnapshotValidationError unless the snapshot is schema-valid and safe to load."""
    errors = validate_against_schema(snapshot, schema or load_schema())
    if errors:
        raise SnapshotValidationError("; ".join(errors[:10]))

    # Boundary rule: this public simulator only ever ingests synthetic data.
    if snapshot["synthetic_only"] is not True:
        raise SnapshotValidationError(
            "synthetic_only must be true: this simulator refuses non-synthetic snapshots"
        )

    # Cross-field consistency the JSON Schema cannot express.
    if _parse_ts(snapshot["window"]["end"]) <= _parse_ts(snapshot["window"]["start"]):
        raise SnapshotValidationError("window.end must be after window.start")
    refs = [s["site_ref"] for s in snapshot["sites"]]
    if refs != sorted(refs) or len(set(refs)) != len(refs):
        raise SnapshotValidationError("sites must be unique and sorted by site_ref ascending")
    if snapshot["overall"]["site_count"] != len(refs):
        raise SnapshotValidationError("overall.site_count does not match number of sites")
    min_sample = snapshot["method"]["min_sample_for_aggregate"]
    by_type = snapshot["source"]["by_type"]
    if sum(by_type.values()) != snapshot["source"]["event_count"]:
        raise SnapshotValidationError("source.by_type does not sum to source.event_count")
    for site in snapshot["sites"]:
        parts = site["intake"]["event_count"] + site["strain"]["signal_count"] + site["lab"]["event_count"]
        if parts != site["event_count"]:
            raise SnapshotValidationError(
                f"site {site['site_ref']}: intake+strain+lab events != event_count"
            )
        ref = site["site_ref"]
        for name, total, parts in (
            ("intake.by_kind", site["intake"]["event_count"], site["intake"]["by_kind"]),
            ("strain.by_kind", site["strain"]["signal_count"], site["strain"]["by_kind"]),
            ("lab.by_kind", site["lab"]["event_count"], site["lab"]["by_kind"]),
        ):
            if sum(parts.values()) != total:
                raise SnapshotValidationError(f"site {ref}: {name} does not sum to its event count")
        lab = site["lab"]
        # every lab event carries an sla_met reading: met + breached + unresolved
        if lab["sla_checks_met"] + lab["sla_checks_breached"] + lab["sla_checks_unresolved"] != lab["event_count"]:
            raise SnapshotValidationError(f"site {ref}: sla_checks_* do not sum to lab.event_count")
        if sum(lab["defects_by_category"].values()) > lab["by_kind"]["defect_reported"]:
            raise SnapshotValidationError(f"site {ref}: defects_by_category exceeds defect_reported")

        # aggregate evidence: n_known + n_excluded must cover exactly the readings behind it
        strain = site["strain"]
        lab_known = lab["sla_checks_met"] + lab["sla_checks_breached"]
        for name, agg, expected_total, expected_known in (
            ("intake.wait_minutes_mean", site["intake"]["wait_minutes_mean"], site["intake"]["event_count"], None),
            ("strain.severity_mean", strain["severity_mean"], strain["signal_count"], None),
            ("strain.strain_index", strain["strain_index"], strain["signal_count"], None),
            ("lab.sla_met_rate", lab["sla_met_rate"], lab["event_count"], lab_known),
        ):
            _check_aggregate(f"site {ref}: {name}", agg, expected_total, expected_known, min_sample)

    # source totals must equal the per-site data (never auto-corrected)
    sites = snapshot["sites"]
    if snapshot["source"]["event_count"] != sum(s["event_count"] for s in sites):
        raise SnapshotValidationError("source.event_count != sum of per-site event_count")
    for type_name, getter in (
        ("ClinicIntakeEvent", lambda s: s["intake"]["event_count"]),
        ("FrontlineStrainSignal", lambda s: s["strain"]["signal_count"]),
        ("LabAccountabilityEvent", lambda s: s["lab"]["event_count"]),
    ):
        if by_type[type_name] != sum(getter(s) for s in sites):
            raise SnapshotValidationError(
                f"source.by_type.{type_name} != sum of per-site counts for that type"
            )
    overall = snapshot["overall"]["strain_index"]
    _check_aggregate(
        "overall.strain_index",
        overall,
        None,
        sum(s["strain"]["strain_index"]["n_known"] for s in sites),
        min_sample,
    )
    if overall["n_excluded"] != sum(s["strain"]["strain_index"]["n_excluded"] for s in sites):
        raise SnapshotValidationError("overall.strain_index.n_excluded != sum over sites")


# ---------------------------------------------------------------------------
# Mapping into simulator structures
# ---------------------------------------------------------------------------


@dataclass
class LoadedSnapshotScenario:
    """Result of loading a snapshot."""

    scenario: Dict[str, Any]
    events: List[Event]
    abstentions: List[Dict[str, Any]] = field(default_factory=list)
    provenance: Dict[str, Any] = field(default_factory=dict)


def _known(agg: Dict[str, Any]) -> Optional[float]:
    return float(agg["value"]) if agg["state"] == "known" else None


def load_snapshot(
    source: Union[str, Dict[str, Any]],
    seed: int = DEFAULT_SEED,
    duration_ticks: int = 200,
) -> LoadedSnapshotScenario:
    """Validate ``source`` (a path or an already-parsed dict) and map it.

    Deterministic: the same snapshot + seed always yields identical output.
    """
    if isinstance(source, str):
        with open(source, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
    else:
        snapshot = source
    validate_snapshot(snapshot)

    rng = random.Random(seed)
    abstentions: List[Dict[str, Any]] = []
    stressors: List[Dict[str, Any]] = []
    # (site, event_type, payload) in a stable order; timestamps assigned afterwards
    drafts: List[tuple] = []

    for site in snapshot["sites"]:
        ref = site["site_ref"]
        intake, strain, lab = site["intake"], site["strain"], site["lab"]

        for kind in ("walk_in", "booked_checkin"):
            for _ in range(intake["by_kind"][kind]):
                drafts.append((ref, "PATIENT_ARRIVAL", {"site_ref": ref, "kind": kind}))
        if intake["wait_minutes_mean"]["state"] == "abstained" and intake["event_count"]:
            abstentions.append({"site_ref": ref, "field": "intake.wait_minutes_mean"})

        index = _known(strain["strain_index"])
        if strain["signal_count"] and index is None:
            abstentions.append({"site_ref": ref, "field": "strain.strain_index"})
        if index is not None:
            sev = round(index / 100.0, 4)
            stressors.append(
                {
                    "triggerTick": 0,  # placed below once all sites are known
                    "type": "OVERLOAD_SURGE",
                    "magnitude": sev,
                    "affectedSystems": [ref],
                    "narrative": (
                        f"Aggregate-derived from snapshot (site {ref}): descriptive strain_index "
                        f"{index} over n_known={strain['strain_index']['n_known']}. "
                        "Unvalidated heuristic, not a clinical measure."
                    ),
                }
            )
            for kind, count in strain["by_kind"].items():
                for _ in range(count):
                    if kind == "queue_overload":
                        drafts.append((ref, "CAPACITY_BREACH", {"site_ref": ref, "kind": kind}))
                    else:
                        drafts.append(
                            (ref, "TENSION_SIGNAL", {"site_ref": ref, "kind": kind, "severity_score": sev})
                        )
        # With an abstained index no severity is invented: queue_overload counts are
        # still real counts, so they are emitted without any severity.
        elif strain["by_kind"]["queue_overload"]:
            for _ in range(strain["by_kind"]["queue_overload"]):
                drafts.append((ref, "CAPACITY_BREACH", {"site_ref": ref, "kind": "queue_overload"}))

        for kind, label in (
            ("sla_checks_met", "LAB_SLA_MET"),
            ("sla_checks_breached", "LAB_SLA_BREACHED"),
            ("sla_checks_unresolved", "LAB_SLA_UNRESOLVED"),
        ):
            for _ in range(lab[kind]):
                drafts.append((ref, label, {"site_ref": ref}))
        for category, count in lab["defects_by_category"].items():
            for _ in range(count):
                drafts.append((ref, "LAB_DEFECT_REPORTED", {"site_ref": ref, "category": category}))
        if lab["sla_met_rate"]["state"] == "abstained" and lab["event_count"]:
            abstentions.append({"site_ref": ref, "field": "lab.sla_met_rate"})

    # Spread stressors over the first half of the run, in site order.
    for i, stressor in enumerate(stressors):
        stressor["triggerTick"] = 10 + i * 15

    # Seeded, stable ordering of events inside the window.
    order = list(range(len(drafts)))
    rng.shuffle(order)
    events: List[Event] = []
    run_id = f"snapshot-{snapshot['window']['start'][:10]}-s{seed}"
    for seq, idx in enumerate(order):
        ref, event_type, payload = drafts[idx]
        events.append(
            Event(
                run_id=run_id,
                event_id=f"{run_id}-e{seq:04d}",
                timestamp=seq * TICK_SECONDS,
                sequence=seq,
                event_type=event_type,
                payload={**payload, "derived_from_snapshot": True},
            )
        )

    overall_index = _known(snapshot["overall"]["strain_index"])
    context: Dict[str, Any] = {
        "hospitalType": "snapshot_synthetic",
        "department": "clinic_and_lab",
    }
    if overall_index is not None:
        context["baselineOverload"] = round(overall_index)
    # beds / maturity are deliberately omitted: the snapshot does not contain them.

    scenario = {
        "id": run_id,
        "name": f"Snapshot replay {snapshot['window']['start'][:10]}",
        "description": (
            "Synthetic replay mapped from an aggregate strain snapshot produced elsewhere. "
            "Not live clinic data. Non-clinical governance rehearsal only."
        ),
        "packId": "snapshot-replay",
        "pillars": [],
        "simulationProfile": "Balanced",
        "durationTicks": duration_ticks,
        "seed": seed,
        "hospitalContext": context,
        "stressors": stressors,
    }
    provenance = {
        "schema_version": snapshot["schema_version"],
        "generated_at": snapshot["generated_at"],
        "window": snapshot["window"],
        "synthetic_only": True,
        "source_event_count": snapshot["source"]["event_count"],
        "method_validated": snapshot["method"]["validated"],
        "site_count": len(snapshot["sites"]),
    }
    return LoadedSnapshotScenario(scenario, events, abstentions, provenance)
