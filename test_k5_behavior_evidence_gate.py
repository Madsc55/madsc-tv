#!/usr/bin/env python3
import unittest
from scripts.k5_behavior_evidence_gate import validate

def rows():
    return [{"legacy_workflow": f"legacy-{n:02d}.yml",
             "migration_decision": "BLOCKED_NEEDS_BEHAVIOR_EVIDENCE"} for n in range(92)]

class K5BehaviorEvidenceTests(unittest.TestCase):
    def test_empty_registry_never_claims_parity(self):
        # The actual CSV is exercised by the workflow; unit checks the registry contract.
        import csv
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "matrix.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                writer.writeheader()
                writer.writerows(rows())
            result = validate(path, {})
            self.assertEqual(result["inventory_total"], 92)
            self.assertEqual(result["evidence_complete_pass_count"], 0)
            self.assertFalse(result["production_parity_verified"])
            self.assertEqual(result["errors"], [])

    def test_unknown_evidence_fails_closed(self):
        import csv
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "matrix.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                writer.writeheader()
                writer.writerows(rows())
            result = validate(path, {"unrecognized.yml": {"decision": "PASS"}})
            self.assertTrue(result["errors"])

    def test_forged_run_url_and_invalid_sha_fail_closed(self):
        import csv
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "matrix.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                writer.writeheader()
                writer.writerows(rows())
            evidence = {"legacy-00.yml": {
                "legacy_sha": "not-a-sha", "replacement_sha": "b" * 40,
                "trigger_comparison": "checked", "input_output_comparison": "checked",
                "failure_comparison": "checked", "write_permission_comparison": "checked",
                "actions_run_url": "https://github.com/Madsc55/madsc-tv/actions/runs/123/../../fake",
                "decision": "PASS"}}
            result = validate(path, evidence)
            self.assertTrue(result["errors"])
            self.assertEqual(result["evidence_complete_pass_count"], 0)

    def test_malformed_submitted_evidence_fails_closed(self):
        import csv
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "matrix.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                writer.writeheader()
                writer.writerows(rows())
            result = validate(path, {"legacy-00.yml": "approved"})
            self.assertTrue(result["errors"])
            self.assertEqual(result["evidence_complete_pass_count"], 0)

    def test_explicit_null_is_malformed_not_missing(self):
        import csv
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "matrix.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                writer.writeheader()
                writer.writerows(rows())
            result = validate(path, {"legacy-00.yml": None})
            self.assertTrue(result["errors"])
            self.assertEqual(result["evidence_complete_pass_count"], 0)

    def test_invalid_inventory_cannot_count_any_pass_candidate(self):
        import csv
        import tempfile
        from pathlib import Path
        record = {"legacy_sha": "a" * 40, "replacement_sha": "b" * 40,
                  "trigger_comparison": "checked", "input_output_comparison": "checked",
                  "failure_comparison": "checked", "write_permission_comparison": "checked",
                  "actions_run_url": "https://github.com/Madsc55/madsc-tv/actions/runs/123",
                  "decision": "PASS"}
        for kind in ("duplicate", "blank", "path", "missing"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "matrix.csv"
                inventory = rows()
                if kind == "duplicate": inventory[-1] = inventory[0].copy()
                elif kind == "blank": inventory[-1]["legacy_workflow"] = ""
                elif kind == "path": inventory[-1]["legacy_workflow"] = "../bad.yml"
                else: inventory.pop()
                with path.open("w", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                    writer.writeheader()
                    writer.writerows(inventory)
                result = validate(path, {"legacy-00.yml": record})
                self.assertTrue(result["errors"])
                self.assertEqual(result["accepted_candidates"], [])
                self.assertEqual(result["evidence_complete_pass_count"], 0)

    def test_non_string_evidence_key_is_rejected(self):
        import csv
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "matrix.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["legacy_workflow", "migration_decision"])
                writer.writeheader()
                writer.writerows(rows())
            result = validate(path, {123: {"decision": "PASS"}})
            self.assertTrue(result["errors"])
            self.assertFalse(result["production_parity_verified"])

if __name__ == "__main__":
    unittest.main()
