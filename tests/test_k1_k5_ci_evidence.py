"""Read-only CI evidence must survive failures without weakening security gates."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
K1 = ROOT / ".github/workflows/k1-protected-write-tests.yml"
K5 = ROOT / ".github/workflows/madsc-05-genel-bakim.yml"
SECURITY = ROOT / ".github/workflows/madsc-01-guvenlik.yml"


class EvidenceContinuityTests(unittest.TestCase):
    def test_k1_evidence_steps_run_after_failed_regression(self):
        source = K1.read_text(encoding="utf-8")
        for name in ("Korunan dosyalari ana dal ile karsilastir",
                     "Tum workflow risk envanterini olustur",
                     "Workflow calistirmadan envanter sayisini dogrula"):
            with self.subTest(step=name):
                self.assertIn("      - name: " + name + "\n        if: ${{ !cancelled() }}", source)
        self.assertIn("      - name: Workflow risk envanterini sakla\n        if: always()", source)
        self.assertIn("      - name: K1 korunan dosya calisma sonu butunluk kontrolu\n        if: always()", source)

    def test_k5_stages_stop_after_failed_security(self):
        source = K5.read_text(encoding="utf-8")
        for stage in ("kademe-1-guvenlik", "kademe-2-kesif", "kademe-3-kanal-test"):
            with self.subTest(stage=stage):
                self.assertIn("needs." + stage + ".result == 'success'", source)
                self.assertNotIn("needs." + stage + ".result != 'cancelled'", source)

    def test_k5_inventory_independent_and_fail_closed(self):
        source = K5.read_text(encoding="utf-8")
        self.assertIn("id: inventory_92\n        if: always()\n        run: python3 scripts/five_category_92_workflow_audit.py", source)
        self.assertLess(source.index("id: inventory_92"), source.index("id: category_evidence"))
        self.assertEqual(source.count('"inventory_92"'), 2)
        self.assertIn('if [[ "${value}" != "success" ]]', source)

    def test_protected_integrity_is_not_confused_with_missing_category_evidence(self):
        source = K5.read_text(encoding="utf-8")
        protected = source.split("      - name: Korunan dosyalar degismedi", 1)[1].split("      - name:", 1)[0]
        self.assertIn("if: always()", protected)
        self.assertIn("--mode check --manifest", protected)
        self.assertNotIn("category_evidence_collect.py --verify", protected)
        category = source.split("      - name: Kategori kanit aktarimini ayri dogrula\n", 1)[1].split("      - name:", 1)[0]
        self.assertIn("if: always()", category)
        self.assertIn("run: python3 scripts/category_evidence_collect.py --verify", category)
        self.assertNotIn("continue-on-error: true", category)

    def test_runtime_rule_acceptance_is_not_waived(self):
        source = SECURITY.read_text(encoding="utf-8")
        self.assertIn("if len(verified) != 26:", source)
        self.assertIn('if [[ "${{ steps.rule_evidence.outcome }}" != "success" ]]', source)

    def test_security_failure_explains_each_unverified_rule(self):
        source = SECURITY.read_text(encoding="utf-8")
        self.assertIn('unresolved = [row for row in rows if row.get("runtime_enforcement_verified") is not True]', source)
        self.assertIn('outstanding_verification', source)
        self.assertIn('::error title=K1 kural', source)
        self.assertIn('GITHUB_STEP_SUMMARY', source)
        self.assertIn('raise SystemExit("K1 KANIT EKSIKLIGI:', source)

    def test_k1_summary_keeps_all_four_gates_visible_after_failure(self):
        source = SECURITY.read_text(encoding="utf-8")
        summary = source.split("      - name: Guvenlik adimlari sonucunu ozetle\n", 1)[1].split("      - name:", 1)[0]
        self.assertIn("if: always()", summary)
        self.assertIn('>> "$GITHUB_STEP_SUMMARY"', summary)
        for step in ("reports", "rule_evidence", "regressions", "protected_integrity"):
            with self.subTest(step=step):
                self.assertIn("steps." + step + ".outcome", summary)
        failure_gate = source.index("      - name: Guvenlik basarisizlik kapisi")
        summary_position = source.index("      - name: Guvenlik adimlari sonucunu ozetle")
        self.assertLess(failure_gate, summary_position)
        self.assertNotIn("continue-on-error: true", summary)

    def test_category_evidence_regressions_are_in_offline_acceptance(self):
        from scripts.acceptance_26_92 import ROOT_SUITES
        self.assertIn("test_five_category_evidence_transfer", ROOT_SUITES)
        self.assertEqual(len(ROOT_SUITES), len(set(ROOT_SUITES)))
        self.assertIn("'scripts/acceptance_26_92.py'", K1.read_text(encoding="utf-8"))

    def test_acceptance_cli_rejects_static_security_failures_even_without_full_flag(self):
        import contextlib
        import io
        import json
        import tempfile
        from unittest.mock import patch
        from scripts import acceptance_26_92

        # No network, workflow execution or fabricated production acceptance.
        # Only test the CLI exit contract given a simulated audit result.
        cases = (
            (False, 1, 0, False, 1),
            (False, 0, 1, False, 1),
            (True, 0, 0, False, 0),
            (True, 0, 0, True, 2),
        )
        for clean, critical, permissions, require_full, expected in cases:
            with self.subTest(clean=clean, critical=critical,
                              permissions=permissions, require_full=require_full):
                with tempfile.TemporaryDirectory() as tmp:
                    output = Path(tmp) / "acceptance.json"
                    report = {"test_suites": [{"suite": "fixture", "passed": True}],
                              "static_security_clean": clean,
                              "critical_ungated_push_count": critical,
                              "missing_explicit_permission_count": permissions,
                              "acceptance_complete": False}
                    argv = ["acceptance_26_92", "--output", str(output)]
                    if require_full:
                        argv.append("--require-full-acceptance")
                    with patch.object(acceptance_26_92, "execute", return_value=report), \
                            patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(acceptance_26_92.main(), expected)
                    self.assertEqual(json.loads(output.read_text(encoding="utf-8")), report)

    def test_trigger_paths_cover_new_regressions(self):
        for workflow in (K1, K5):
            source = workflow.read_text(encoding="utf-8")
            for path in ("scripts/k1_reviewed_readonly_scanner.py",
                         "tests/test_k1_reviewed_readonly_scanner.py",
                         "tests/test_k1_k5_ci_evidence.py"):
                with self.subTest(workflow=workflow.name, path=path):
                    self.assertIn("'"+path+"'", source)


if __name__ == "__main__":
    unittest.main()
