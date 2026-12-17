"""Tests for engine/snapshot_loader.py and scripts/demo_clinic_day.py (synthetic data only)."""

import copy
import io
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "engine"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from snapshot_loader import SnapshotValidationError, load_snapshot, validate_snapshot  # noqa: E402

EXAMPLE = os.path.join(ROOT, "schemas", "examples", "strain_snapshot.synthetic.json")


def example():
    with open(EXAMPLE, "r", encoding="utf-8") as handle:
        return json.load(handle)


class SnapshotLoaderTests(unittest.TestCase):
    def test_example_validates_and_maps(self):
        loaded = load_snapshot(EXAMPLE)
        self.assertTrue(loaded.provenance["synthetic_only"])
        self.assertFalse(loaded.provenance["method_validated"])
        self.assertEqual(loaded.scenario["packId"], "snapshot-replay")
        self.assertGreater(len(loaded.events), 0)

    def test_deterministic_for_same_seed_and_differs_across_seeds(self):
        a = load_snapshot(EXAMPLE, seed=1)
        b = load_snapshot(EXAMPLE, seed=1)
        c = load_snapshot(EXAMPLE, seed=2)
        self.assertEqual([e.to_dict() for e in a.events], [e.to_dict() for e in b.events])
        self.assertNotEqual([e.event_type for e in a.events], [e.event_type for e in c.events])

    def test_abstention_is_not_imputed(self):
        loaded = load_snapshot(EXAMPLE)
        affected = [s["affectedSystems"][0] for s in loaded.scenario["stressors"]]
        self.assertEqual(affected, ["syn-clinic-a"])  # syn-clinic-b abstained
        self.assertIn({"site_ref": "syn-clinic-b", "field": "strain.strain_index"}, loaded.abstentions)
        for ev in loaded.events:
            if ev.payload.get("site_ref") == "syn-clinic-b":
                self.assertNotIn("severity_score", ev.payload)
        # no abstention is reported for a site with no intake events at all
        self.assertNotIn({"site_ref": "syn-lab-1", "field": "intake.wait_minutes_mean"}, loaded.abstentions)

    def test_events_feed_existing_reflective_engine(self):
        from reflective_state import generate_reflective_snapshot

        snap = generate_reflective_snapshot(load_snapshot(EXAMPLE).events)
        self.assertTrue(0.0 <= snap.governance_state.governance_drift <= 1.0)

    def test_refuses_non_synthetic(self):
        snap = example()
        snap["synthetic_only"] = False
        with self.assertRaises(SnapshotValidationError):
            load_snapshot(snap)

    def test_rejects_schema_violations(self):
        snap = example()
        snap["extra"] = 1
        with self.assertRaises(SnapshotValidationError):
            validate_snapshot(snap)
        snap = example()
        del snap["window"]
        with self.assertRaises(SnapshotValidationError):
            validate_snapshot(snap)
        snap = example()
        snap["sites"][0]["strain"]["strain_index"] = {"state": "known", "value": 1}
        with self.assertRaises(SnapshotValidationError):
            validate_snapshot(snap)

    def test_rejects_inconsistent_counts(self):
        snap = example()
        snap["source"]["event_count"] += 1
        with self.assertRaises(SnapshotValidationError):
            validate_snapshot(snap)

    def test_rejects_inconsistent_nested_counts(self):
        mutations = [
            lambda s: s["sites"][0]["intake"]["by_kind"].__setitem__("walk_in", 999),
            lambda s: s["sites"][0]["strain"]["by_kind"].__setitem__("queue_overload", 99),
            lambda s: s["sites"][2]["lab"]["by_kind"].__setitem__("dispatched", 99),
            lambda s: s["sites"][2]["lab"].__setitem__("sla_checks_met", 99),
            lambda s: s["sites"][2]["lab"]["defects_by_category"].__setitem__("FRACTURE", 5),
        ]
        for mutate in mutations:
            snap = example()
            mutate(snap)
            with self.assertRaises(SnapshotValidationError):
                validate_snapshot(snap)

    def test_rejects_inconsistent_source_totals_and_aggregates(self):
        cases = {
            "source.event_count": lambda s: (s["source"].__setitem__("event_count", 34),
                                             s["source"]["by_type"].__setitem__("LabAccountabilityEvent", 11)),
            "by_type intake": lambda s: (s["source"]["by_type"].__setitem__("ClinicIntakeEvent", 15),
                                         s["source"]["by_type"].__setitem__("FrontlineStrainSignal", 8)),
            "by_type strain swap": lambda s: (s["source"]["by_type"].__setitem__("FrontlineStrainSignal", 10),
                                              s["source"]["by_type"].__setitem__("LabAccountabilityEvent", 9)),
            "known below min sample": lambda s: s["sites"][1]["strain"].__setitem__(
                "strain_index", {"state": "known", "value": 50.0, "n_known": 1, "n_excluded": 1}),
            "abstained above min sample": lambda s: s["sites"][0]["strain"]["strain_index"].update(
                {"state": "abstained", "reason": "insufficient_sample"}) or s["sites"][0]["strain"]["strain_index"].pop("value", None),
            "excluded miscounted": lambda s: s["sites"][0]["intake"]["wait_minutes_mean"].__setitem__("n_excluded", 0),
            "sla n_known": lambda s: s["sites"][2]["lab"]["sla_met_rate"].update({"n_known": 8, "n_excluded": 2}),
            "overall n_known": lambda s: s["overall"]["strain_index"].__setitem__("n_known", 9),
        }
        for name, mutate in cases.items():
            snap = example()
            mutate(snap)
            with self.subTest(case=name):
                with self.assertRaises(SnapshotValidationError) as ctx:
                    validate_snapshot(snap)
                self.assertNotIn("oneOf", str(ctx.exception), "must fail the cross-check, not the schema")

    def test_input_not_mutated(self):
        snap = example()
        before = copy.deepcopy(snap)
        load_snapshot(snap)
        self.assertEqual(snap, before)


class DemoTests(unittest.TestCase):
    def run_demo(self):
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts", "demo_clinic_day.py")],
            capture_output=True, text=True, check=True,
        ).stdout

    def test_demo_is_reproducible_and_states_boundaries(self):
        first, second = self.run_demo(), self.run_demo()
        self.assertEqual(first, second)
        self.assertIn("ABSTAINED: insufficient_sample", first)
        self.assertIn("not live clinic data", first)
        for stage in ("Voice", "Clinic Ops", "Lab Accountability", "Governance Report"):
            self.assertIn(stage, first)


if __name__ == "__main__":
    unittest.main()
