import unittest
from scripts.protected_playlist_audit import audit_master


def entry(group, name, identity, url, directive=""):
    return (f'#EXTINF:-1 tvg-id="{identity}" tvg-name="{name}" group-title="{group}",{name}\n'
            + (directive + "\n" if directive else "") + url + "\n")


def playlist(*records):
    return "#EXTM3U\n" + "".join(records)


class MasterAuditTests(unittest.TestCase):
    def test_category_distribution_does_not_increase_master_count(self):
        a, b = "https://example.invalid/a", "https://example.invalid/b"
        result = audit_master(playlist(
            entry("📺 HEPSİ (2)", "STAR TV", "star", a),
            entry("📺 HEPSİ (2)", "SHOW TV", "show", a),
            entry("ULUSAL (2)", "STAR TV", "star", a),
            entry("ULUSAL (2)", "SHOW TV", "show", a),
            entry("YEDEKLER (1)", "STAR TV", "star", b)))
        self.assertEqual(result["master_count"], 2)
        self.assertEqual(result["total_category_records_not_master_count"], 5)
        self.assertFalse(result["errors"])
        self.assertFalse(result["identity_review"])

    def test_alternative_url_and_program_selector_are_not_exact_duplicates(self):
        a, b = "https://example.invalid/a", "https://example.invalid/b"
        result = audit_master(playlist(
            entry("HEPSİ (3)", "NOW 1080P FHD", "now", a, "#EXTVLCOPT:program=1"),
            entry("HEPSİ (3)", "NOW 1080P FHD", "now", a, "#EXTVLCOPT:program=2"),
            entry("HEPSİ (3)", "NOW 1080P FHD", "now", b)))
        self.assertFalse(result["errors"])
        self.assertEqual(result["master_count"], 3)
        self.assertFalse(result["exact_duplicates"])

    def test_wrong_category_count_and_exact_duplicate_are_detected(self):
        record = entry("HEPSİ (3)", "TRT 1", "trt", "https://example.invalid/a")
        result = audit_master(playlist(record, record))
        self.assertEqual(result["master_count"], 2)
        self.assertEqual(len(result["exact_duplicates"]), 1)
        self.assertEqual(len(result["errors"]), 2)

    def test_active_url_not_in_master_is_detected_but_backup_is_not(self):
        result = audit_master(playlist(
            entry("HEPSİ (1)", "TRT 1", "trt", "https://example.invalid/a"),
            entry("HABER (1)", "NTV", "ntv", "https://example.invalid/b"),
            entry("YEDEKLER (1)", "STAR", "star", "https://example.invalid/c")))
        self.assertEqual(len(result["active_url_outside_master"]), 1)
        self.assertTrue(result["errors"])

    def test_same_url_different_channel_identity_requires_review_not_deletion(self):
        url = "https://example.invalid/a"
        result = audit_master(playlist(
            entry("HEPSİ (1)", "STAR TV", "star", url),
            entry("ULUSAL (1)", "SHOW TV", "show", url)))
        self.assertEqual(len(result["identity_review"]), 1)
        self.assertFalse(result["automatic_changes"])

    def test_exact_promoted_record_must_not_remain_in_backup(self):
        url = "https://example.invalid/a"
        result = audit_master(playlist(
            entry("HEPSİ (1)", "TRT 2 720P HD", "trt2", url),
            entry("YEDEKLER (1)", "TRT 2 720P HD", "trt2", url)))
        self.assertEqual(len(result["master_backup_exact_duplicates"]), 1)
        self.assertTrue(result["errors"])
        self.assertFalse(result["automatic_changes"])

    def test_different_backup_url_quality_identity_or_program_is_preserved(self):
        a, b = "https://example.invalid/a", "https://example.invalid/b"
        result = audit_master(playlist(
            entry("HEPSİ (1)", "TRT 2 720P HD", "trt2", a, "#EXTVLCOPT:program=1"),
            entry("YEDEKLER (4)", "TRT 2 720P HD", "trt2", b, "#EXTVLCOPT:program=1"),
            entry("YEDEKLER (4)", "TRT 2 1440P QHD", "trt2", a, "#EXTVLCOPT:program=1"),
            entry("YEDEKLER (4)", "TRT 2 720P HD", "other", a, "#EXTVLCOPT:program=1"),
            entry("YEDEKLER (4)", "TRT 2 720P HD", "trt2", a, "#EXTVLCOPT:program=2")))
        self.assertFalse(result["master_backup_exact_duplicates"])
        self.assertFalse(result["errors"])

    def test_missing_master_and_missing_record_url_are_detected(self):
        r = audit_master(playlist(entry("ULUSAL (1)", "TRT 1", "trt", "https://example.invalid/a")))
        self.assertTrue(r["errors"])
        self.assertIsNone(r["master_count"])
        r = audit_master(playlist('#EXTINF:-1 group-title="HEPSİ (1)",TRT 1\n'))
        self.assertTrue(r["errors"])


if __name__ == "__main__":
    unittest.main()
