import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from scripts.k1_24_rule_evidence import audit, EVIDENCE

class K124RuleEvidenceTests(unittest.TestCase):
    def test_documented_rules(self):
        result = audit()
        self.assertTrue(result["rule_count_valid"])
        self.assertEqual(len(result["rows"]), 26)
        self.assertEqual(result["documented_rules"], list(range(1, 27)))
        self.assertEqual(set(EVIDENCE), set(range(1, 27)))

    def test_test_candidates_are_visible_but_not_runtime_proof(self):
        rows = {row["rule"]: row for row in audit()["rows"]}
        for number in (1, 2, 17, 21, 24, 25):
            with self.subTest(rule=number):
                self.assertTrue(rows[number]["automated_test_candidates"])
                self.assertEqual(rows[number]["automated_test_files_present"],
                                 rows[number]["automated_test_candidates"])
                self.assertFalse(rows[number]["runtime_enforcement_verified"])

    def test_evidence_counts_are_consistent(self):
        report = audit()
        self.assertEqual(report["partial_evidence_count"] + report["needs_evidence_count"], 26)
        self.assertEqual(report["runtime_unverified_rule_numbers"], list(range(1, 27)))
        self.assertFalse(report["runtime_acceptance_allowed"])

    def test_existing_missing_evidence_is_mapped_without_runtime_acceptance(self):
        report = audit()
        self.assertEqual(report["partial_evidence_count"], 26)
        self.assertEqual(report["needs_evidence_count"], 0)
        row8 = report["rows"][7]
        self.assertEqual(row8["historical_named_positive_decision_count"], 4)
        self.assertFalse(row8["current_playback_verified"])
        self.assertFalse(row8["runtime_enforcement_verified"])
        for number in (7, 9, 10, 11, 12, 13, 14, 16, 18, 20, 23):
            row = report["rows"][number - 1]
            self.assertTrue(row["evidence_file_exists"])
            self.assertTrue(row["automated_test_candidates"])
            self.assertEqual(row["automated_test_candidates"], row["automated_test_files_present"])
            self.assertFalse(row["runtime_enforcement_verified"])

    def test_working_history_does_not_infer_approval(self):
        import json
        from scripts.k1_24_rule_evidence import historical_working_decision_count
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "decisions.json"
            self.assertEqual(historical_working_decision_count(p), 0)
            for raw in ({}, {"working_preserved":["A"]},
                        {"source":"User-tested in IBO Player","status":"technical_success","working_preserved":["A"]},
                        {"source":"User-tested in IBO Player","status":"user_confirmed_not_working_removed_from_main","working_preserved":["A", None]}):
                p.write_text(json.dumps(raw), encoding="utf-8")
                self.assertEqual(historical_working_decision_count(p), 0)
            p.write_text(json.dumps({"source":"User-tested in IBO Player",
                "status":"user_confirmed_not_working_removed_from_main",
                "working_preserved":["A", "A", "B"]}), encoding="utf-8")
            self.assertEqual(historical_working_decision_count(p), 2)

    def test_duplicate_missing_or_extra_numbered_rules_do_not_pass(self):
        from scripts import k1_24_rule_evidence as evidence
        original = evidence.RULES.read_text(encoding="utf-8")
        agents = evidence.AGENT_RULES.read_text(encoding="utf-8")
        cases = (
            (original + "\n1. Duplicate\n", agents),
            (original, agents + "\n## Kural 25: Duplicate\n"),
            (original.replace("1. Ana listedeki", "27. Ana listedeki", 1), agents),
            (original, agents + "\n## Kural 27: Extra\n"),
        )
        for rules_text, agent_text in cases:
            with tempfile.TemporaryDirectory() as tmp:
                rules_file = Path(tmp) / "rules.md"
                agent_file = Path(tmp) / "agents.md"
                rules_file.write_text(rules_text, encoding="utf-8")
                agent_file.write_text(agent_text, encoding="utf-8")
                with patch.object(evidence, "RULES", rules_file), patch.object(evidence, "AGENT_RULES", agent_file):
                    self.assertFalse(evidence.audit()["rule_count_valid"])

    def test_combined_acceptance_rejects_invalid_rule_document_even_with_26_rows(self):
        from scripts import acceptance_26_92
        fixture_result = SimpleNamespace(returncode=0, stdout="Ran 1 test in 0.01s", stderr="")
        with patch.object(acceptance_26_92.subprocess, "run", return_value=fixture_result), \
             patch("scripts.k1_24_rule_evidence.audit", return_value={"rows": [{}] * 26, "rule_count_valid": False}), \
             patch("scripts.five_category_92_workflow_audit.inspect", return_value={"total": 92}), \
             patch("scripts.k1_workflow_risk_inventory.audit", return_value={}):
            report = acceptance_26_92.execute()
        self.assertTrue(report["audit_errors"])
        self.assertFalse(report["acceptance_complete"])

    def test_unverified_rules_are_not_marked_complete(self):
        result = audit()
        self.assertEqual(result["fully_verified_rules"], 0)
        self.assertTrue(all(row["status"] in ("PARTIAL_EVIDENCE", "NEEDS_EVIDENCE") for row in result["rows"]))

if __name__ == "__main__":
    unittest.main()
