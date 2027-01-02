"""Read-only evidence matrix for all 26 approved MADSC TV safety rules.

A passing audit validates inventory completeness, NOT runtime enforcement.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "GUVENLIK_KURALLARI.md"
AGENT_RULES = ROOT / "AGENTS.md"
EVIDENCE = {
    1: ("tools/protected_write_gate.py", "Runtime and main-list change authorization"),
    2: ("scripts/k1_protected_integrity.py", "Channel metadata and authorized change comparison"),
    3: ("scripts/k1_protected_integrity.py", "IBO favorites and category order on device"),
    4: ("tools/protected_write_gate.py", "Explicit authorization for category movement"),
    5: ("scripts/k1_protected_integrity.py", "New channel approvals and alphabetical ordering"),
    6: ("scripts/k1_protected_integrity.py", "External and device backups"),
    7: ("scripts/central_isolated_git_restore.py", "Actual deleted-channel restoration remains to be demonstrated"),
    8: ("madsc_kesif/kullanici_ibo_kararlari_2026-10-11.json", "Historical named working decisions only; exact URL/identity and production decision enforcement still need verification"),
    9: ("scripts/discovery_history_restore.py", "User failure decisions and technical history retention in production"),
    10: ("scripts/central_duplicate_test_audit.py", "Scheduled URL retest deduplication in production"),
    11: ("scripts/category_candidate_scoring.py", "Alternative URL review and production isolation from active list"),
    12: ("scripts/central_source_reconciliation.py", "Live discovery candidate deduplication and durable queue"),
    13: ("scripts/category_candidate_media.py", "Actual video/audio/resolution/continuity observations for permitted sources"),
    14: ("scripts/central_identity_epg_logo_audit.py", "Actual station identity verified independently of technical playback"),
    15: ("GUVENLIK_KURALLARI.md", "Real IBO Player device confirmation"),
    16: ("scripts/central_ibo_review_queue.py", "Production pending candidate progression and restart continuity"),
    17: ("tools/protected_write_gate.py", "Approval for protected list edits"),
    18: ("scripts/discovery_history_restore.py", "Complete owner decision and change history retention in production"),
    19: ("DEVAM_NOTU.md", "Complete handoff and task trail"),
    20: ("scripts/central_backup_evidence.py", "Actual pre-edit restorable snapshot before each approved write"),
    21: ("tools/protected_write_gate.py", "All production writers runtime gate enforcement"),
    22: ("scripts/k1_protected_integrity.py", "Authorized post-edit M3U ordering and URL checks"),
    23: ("scripts/disaster_recovery_dry_run.py", "Actual rollback target for each approved write and safe recovery"),
    24: ("tools/workflow_failure_gate.py", "Cross-run failure streak and stop/recovery in production"),
    25: ("AGENTS.md", "Actual GitHub Actions run ID and successful result for each code change"),
    26: ("AGENTS.md", "Turkish user-visible workflow job and step names for new or edited tests"),
}


# Test files provide inspectable automated evidence, not proof of production enforcement.
TEST_EVIDENCE = {
    7: ("test_central_isolated_git_restore.py",),
    8: ("tests/test_k1_24_rule_evidence.py",),
    9: ("test_five_category_discovery_history.py", "test_ana_liste_saglik.py"),
    10: ("test_central_duplicate_test_audit.py", "test_five_category_discovery_history.py"),
    11: ("test_five_category_candidate_scoring.py", "test_central_ibo_review_queue.py"),
    12: ("test_central_source_reconciliation.py", "test_five_category_discovery_history.py"),
    13: ("test_five_category_candidate_media.py", "test_ana_liste_saglik.py"),
    14: ("test_central_identity_epg_logo_audit.py",),
    16: ("test_central_ibo_review_queue.py", "test_five_category_discovery_history.py"),
    18: ("test_five_category_discovery_history.py", "test_five_category_stability_history.py"),
    20: ("test_central_backup_evidence.py", "test_central_isolated_git_restore.py"),
    23: ("test_central_isolated_git_restore.py",),
    1: ("tests/test_protected_write_gate.py",),
    2: ("test_five_category_runtime_integrity.py",),
    3: ("test_five_category_runtime_integrity.py",),
    4: ("tests/test_protected_write_gate.py",),
    5: ("test_five_category_runtime_integrity.py",),
    17: ("tests/test_protected_write_gate.py",),
    19: ("tests/test_k1_24_rule_evidence.py",),
    21: ("tests/test_k1_legacy_writer_guards.py", "tests/test_protected_write_gate.py"),
    22: ("test_five_category_runtime_integrity.py",),
    26: ("tests/test_k1_legacy_writer_guards.py",),
    24: ("tests/test_k1_failure_gate.py",),
    25: ("tests/test_k1_24_rule_evidence.py",),
}


def historical_working_decision_count(path):
    """Count recorded positive names, not current playback or URL-level proof."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return 0
    if not isinstance(raw, dict) or raw.get("source") != "User-tested in IBO Player":
        return 0
    if raw.get("status") != "user_confirmed_not_working_removed_from_main":
        return 0
    names = raw.get("working_preserved")
    if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
        return 0
    return len(set(n.strip() for n in names))


def audit():
    source = RULES.read_text(encoding="utf-8")
    numbered = [int(n) for n in re.findall(r"(?m)^(\d+)\.\s", source)]
    agent_source = AGENT_RULES.read_text(encoding="utf-8")
    agent_numbered = [int(n) for n in re.findall(r"(?m)^## Kural (\d+):", agent_source)]
    rows = []
    for number in range(1, 27):
        artifact, missing = EVIDENCE[number]
        exists = bool(artifact and (ROOT / artifact).is_file())
        historical_count = historical_working_decision_count(ROOT / artifact) if number == 8 and exists else 0
        partial = (historical_count > 0) if number == 8 else exists
        test_paths = TEST_EVIDENCE.get(number, ())
        tests_present = [p for p in test_paths if (ROOT / p).is_file()]
        rows.append({
            "rule": number,
            "evidence_candidate": artifact,
            "evidence_file_exists": exists,
            "automated_test_candidates": list(test_paths),
            "automated_test_files_present": tests_present,
            **({"historical_named_positive_decision_count": historical_count,
                "current_playback_verified": False} if number == 8 else {}),
            "runtime_enforcement_verified": False,
            "status": "PARTIAL_EVIDENCE" if partial else "NEEDS_EVIDENCE",
            "outstanding_verification": missing,
        })
    return {
        "documented_rules": sorted(set(numbered) | set(agent_numbered)),
        "partial_evidence_count": sum(row["status"] == "PARTIAL_EVIDENCE" for row in rows),
        "needs_evidence_count": sum(row["status"] == "NEEDS_EVIDENCE" for row in rows),
        "runtime_unverified_rule_numbers": [row["rule"] for row in rows if not row["runtime_enforcement_verified"]],
        "runtime_acceptance_allowed": all(row["runtime_enforcement_verified"] for row in rows),
        "expected_rule_count": 26,
        "rule_count_valid": sorted(numbered) == list(range(1, 25)) and sorted(agent_numbered) == [25, 26],
        "rows": rows,
        "fully_verified_rules": 0,
        "limitations": "File and test existence is NOT enforcement proof. Device, live authorization, restoration and Actions run evidence remain separate.",
    }

if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["rule_count_valid"] and len(report["rows"]) == 26 else 1)
