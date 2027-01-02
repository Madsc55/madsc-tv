import datetime as dt
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock
import urllib.error
from scripts.dynamic_catalogue_sources import collect, configured_inventory, read_json, safe_catalog_path, QUERIES, MAX_SCAN_SECONDS, MAX_GITHUB_SEARCHES, MAX_GITLAB_SEARCHES, query_plan, turkish_filename_hint, catalogue_project_hint, source_growth_summary, turkish_fold, turkish_character_hint, metadata_date, add_file_freshness, MAX_FILE_HISTORY_REQUESTS, declared_upstream_hints, catalogue_blob_identity, catalogue_content_summary, reviewed_project_hints, catalogue_path_growth


class DynamicCatalogueTests(unittest.TestCase):
    def test_path_filters(self):
        for path in ("tr.m3u", "list/Turkce.m3u8", "streams/tr.m3u"):
            self.assertTrue(safe_catalog_path(path))
        for path in ("streams/channel.m3u8", "radyo.m3u", "vod/movie.m3u", "../x.m3u", "/x.m3u", "x.ts"):
            self.assertFalse(safe_catalog_path(path))

    def test_rotating_terms_cover_all_queries_without_more_requests(self):
        day = dt.date(2027, 1, 2)
        self.assertEqual(len(QUERIES), 33)
        self.assertEqual(len(set(QUERIES)), len(QUERIES))
        for budget in (MAX_GITHUB_SEARCHES, MAX_GITLAB_SEARCHES):
            seen = set()
            days = (len(QUERIES) - 1 + budget - 2) // (budget - 1)
            for n in range(days):
                plan = query_plan(day + dt.timedelta(days=n), budget)
                self.assertEqual(len(plan), budget)
                self.assertEqual(plan[0], QUERIES[0])
                self.assertEqual(len(set(plan)), budget)
                seen.update(plan)
            self.assertEqual(seen, set(QUERIES))

    def test_turkish_alphabet_variants_and_scope_filters(self):
        self.assertEqual(turkish_fold("ÇĞIİÖŞÜ çğıiöşü"), "cgiiosu cgiiosu")
        for path in ("TÜRKÇEKANALLAR.m3u", "TürkiyeTV.m3u8", "TürkİPTV.m3u", "TurkceIPTV.m3u", "Tu\u0308rkc\u0327e.m3u"):
            self.assertTrue(turkish_filename_hint(path), path)
        self.assertTrue(turkish_character_hint("TÜRKÇEKANALLAR.m3u"))
        self.assertFalse(turkish_character_hint("TurkceIPTV.m3u"))
        self.assertFalse(turkish_character_hint("Österreich.m3u"))
        for path in ("Türkçe/RADYO.m3u", "Türkçe/ŞİFRELİ.m3u", "Türkçe/Ücretli.m3u", "Türkçe/Yabancı.m3u"):
            self.assertFalse(safe_catalog_path(path), path)
        self.assertTrue(safe_catalog_path("Türkçe/Şifresiz.m3u"))

    def test_turkish_accent_and_plain_queries_both_present(self):
        for accented, plain in (("türkiye iptv m3u","turkiye iptv m3u"), ("türk kanalları","turk kanallari"),
                                ("türkçe m3u8","turkce m3u8"), ("iptv türkiye","iptv turkiye")):
            self.assertIn(accented, QUERIES)
            self.assertIn(plain, QUERIES)
            self.assertEqual(turkish_fold(accented), plain)

    def test_turkish_filename_hint_is_prioritized_not_approved(self):
        for path in ("TR.m3u", "Dünya/Türkçe.m3u8", "Türkiye IPTV.m3u", "TurkKanallari.m3u", "KKTc.m3u"):
            self.assertTrue(turkish_filename_hint(path))
        self.assertFalse(turkish_filename_hint("country/sweden.m3u"))
        def fake(url):
            if "/git/trees/" in url:
                return {"tree": [{"type":"blob", "path":f"a{i:02}.m3u"} for i in range(25)]
                        + [{"type":"blob", "path":"z/Türkçe.m3u"}, {"type":"blob", "path":"a/Turkce.m3u"}]}
            if "github.com" in url:
                return {"items":[{"full_name":"demo/public", "private":False,
                                  "pushed_at":"2027-01-01", "default_branch":"main"}]}
            return []
        r = collect(fake, dt.date(2027,1,2))
        row = r["candidates"][0]
        self.assertEqual(row["catalogue_paths"][0], "z/Türkçe.m3u")
        self.assertEqual(r["turkish_filename_hint_count"], 2)
        self.assertEqual(r["turkish_character_filename_hint_count"], 1)
        self.assertEqual(row["status"], "SOURCE_CANDIDATE_NOT_VERIFIED")
        self.assertIsNone(r["channel_count"])

    def test_project_hint_collapses_raw_and_pages_without_loading_contents(self):
        self.assertEqual(catalogue_project_hint("https://raw.githubusercontent.com/Owner/TV/main/tr.m3u"),
                         catalogue_project_hint("https://owner.github.io/tv/languages/tur.m3u"))
        self.assertEqual(catalogue_project_hint("https://gitlab.com/Team/Sub/TV/-/raw/main/tr.m3u"),
                         "gitlab:team/sub/tv")
        self.assertIsNone(catalogue_project_hint("https://owner.github.io/tr.m3u"))
        self.assertIsNone(catalogue_project_hint("https://other.example/tr.m3u"))
        self.assertIsNone(catalogue_project_hint("https://u@raw.githubusercontent.com/a/b/main/tr.m3u"))

    def test_source_growth_does_not_count_existing_forks_or_unverified_paths(self):
        inventory = {"registered": 4, "distinct_catalogue_addresses": 4,
                     "sources": [{"project_hint": "github:owner/tv"}]*3 + [{"project_hint": None}]}
        report = {"candidates": [
            {"platform":"github","repository":"Owner/TV","catalogue_paths":["a.m3u","b.m3u"]},
            {"platform":"github","repository":"copy/tv","fork_or_mirror_hint":True,"catalogue_paths":["tr.m3u"]},
            {"platform":"gitlab","repository":"new/tv","catalogue_paths":["tr.m3u","tur.m3u"]}]}
        s = source_growth_summary(report, inventory)
        self.assertEqual(s["registered_project_hint_count"],1)
        self.assertEqual(s["registered_project_hint_sizes"],{"github:owner/tv":3})
        self.assertEqual(s["remaining_distinct_addresses_to_target"],302)
        self.assertEqual(s["unresolved_registry_project_hints"],1)
        self.assertEqual(s["catalogue_path_relation_counts"],{
            "REGISTERED_PROJECT_HINT":2,"FORK_OR_MIRROR_HINT":1,"DECLARED_REGISTERED_UPSTREAM_HINT":0,"UNREGISTERED_REPOSITORY_NOT_VERIFIED":2})
        self.assertEqual(s["verified_new_sources"],0)
        self.assertFalse(s["registry_modified"])
        self.assertFalse(s["independence_verified"])

    def test_file_freshness_distinguishes_recent_repo_and_old_file(self):
        def row(name, paths):
            return {"platform":"github","repository":name,"branch":"main",
                    "registry_relation":"UNREGISTERED_REPOSITORY_NOT_VERIFIED","catalogue_paths":paths}
        report={"search_coverage":{"github":{"stopped":False},"gitlab":{"stopped":False}},
                "candidates":[row("new/one",["TR.m3u","tr2.m3u"]),row("new/two",["Türkçe.m3u"])]}
        calls=[]
        def fake(url):
            calls.append(url)
            stamp="2026-01-01T10:00:00Z" if "/one/" in url else "2027-01-01T10:00:00Z"
            return [{"commit":{"committer":{"date":stamp},"message":"do not persist"}}]
        out=add_file_freshness(report,fake,dt.date(2027,1,2))
        self.assertEqual(out["statuses"]["OLDER_THAN_90_DAYS"],2)
        self.assertEqual(out["statuses"]["RECENT_7_DAYS"],1)
        self.assertEqual(out["dated_paths"],3)
        self.assertFalse(out["source_or_playback_verified"])
        self.assertIn("/two/commits?",calls[0])
        self.assertIn("/one/commits?",calls[1])
        self.assertTrue(all("per_page=1" in x and "/commits?" in x for x in calls))
        self.assertNotIn("do not persist", str(report))
        self.assertIsNone(metadata_date("not-a-date"))
        self.assertIsNone(metadata_date("2027-02-30"))

    def test_file_history_access_denied_stops_without_retry(self):
        report={"search_coverage":{"github":{"stopped":False},"gitlab":{"stopped":False}},
                "candidates":[{"platform":"github","repository":"new/tv","branch":"main",
                               "registry_relation":"UNREGISTERED_REPOSITORY_NOT_VERIFIED",
                               "catalogue_paths":["TR.m3u","turk.m3u"]}]}
        calls=[]
        def fake(url):
            calls.append(url)
            raise urllib.error.HTTPError(url,429,"rate limited",{},None)
        out=add_file_freshness(report,fake,dt.date(2027,1,2))
        self.assertEqual(len(calls),1)
        self.assertEqual(out["statuses"]["METADATA_ERROR"],1)
        self.assertEqual(out["statuses"]["NOT_CHECKED_PLATFORM_STOPPED"],1)

    def test_file_history_rejects_diff_and_unbounded_requests(self):
        for url in ("https://api.github.com/repos/a/b/commits/abc",
                    "https://api.github.com/repos/a/b/commits?path=tr.m3u&sha=main&per_page=100",
                    "https://api.github.com/repos/a/b/commits?path=../tr.m3u&sha=main&per_page=1",
                    "https://gitlab.com/api/v4/projects/a%2Fb/repository/commits?path=tr.m3u&ref_name=main&per_page=1&with_stats=true"):
            with self.assertRaises(ValueError):
                read_json(url)

    def test_file_history_budget_and_invalid_future_date(self):
        report={"search_coverage":{"github":{"stopped":False},"gitlab":{"stopped":False}},
                "candidates":[{"platform":"gitlab","repository":"new/tv","branch":"main",
                               "registry_relation":"UNREGISTERED_REPOSITORY_NOT_VERIFIED",
                               "catalogue_paths":["tr"+str(i)+".m3u" for i in range(MAX_FILE_HISTORY_REQUESTS+4)]}]}
        out=add_file_freshness(report,lambda url:[{"committed_date":"2099-01-01T00:00:00Z"}],dt.date(2027,1,2))
        self.assertEqual(out["attempted"],MAX_FILE_HISTORY_REQUESTS)
        self.assertEqual(out["statuses"]["DATE_UNAVAILABLE"],MAX_FILE_HISTORY_REQUESTS)
        self.assertEqual(out["statuses"]["NOT_CHECKED_LIMIT"],4)

    def test_file_history_covers_twenty_nine_without_repeating_paths(self):
        def make_report():
            return {"search_coverage":{"github":{"stopped":False},"gitlab":{"stopped":False}},
                    "candidates":[{"platform":"github","repository":"demo/catalogue","branch":"main",
                                   "registry_relation":"UNREGISTERED_REPOSITORY_NOT_VERIFIED",
                                   "catalogue_paths":["TR"+str(i)+".m3u" for i in range(29)] + ["TR0.m3u"]}]}
        calls=[]
        def fake(url):
            calls.append(url)
            return [{"commit":{"committer":{"date":"2027-01-01T10:00:00Z"}}}]
        out=add_file_freshness(make_report(),fake,dt.date(2027,1,2))
        self.assertEqual(len(set(calls)),29)
        self.assertEqual(len(calls),29)
        self.assertEqual(out["dated_paths"],29)
        self.assertEqual(out["recent_90_days"],29)
        self.assertEqual(len(out["candidate_set_sha256"]),64)
        changed=make_report()
        changed["candidates"][0]["catalogue_paths"][0]="other.m3u"
        other=add_file_freshness(changed,fake,dt.date(2027,1,2))
        self.assertNotEqual(out["candidate_set_sha256"],other["candidate_set_sha256"])

    def test_declared_upstream_requires_explicit_dependency(self):
        projects={"github:iptv-org/iptv","github:dearbulut/iptv"}
        self.assertEqual(declared_upstream_hints("Rebuilt daily from iptv-org",projects),["github:iptv-org/iptv"])
        self.assertEqual(declared_upstream_hints("based on Dearbulut",projects),["github:dearbulut/iptv"])
        self.assertEqual(declared_upstream_hints("alternative to iptv-org",projects),[])
        self.assertEqual(declared_upstream_hints("based on not-iptv-org-fake",set()),[])

    def test_tree_budget_prioritizes_other_repositories_and_separates_declared_derivative(self):
        tree_calls=[]
        known={"github:iptv-org/iptv"}
        def fake(url):
            if "/git/trees/" in url:
                tree_calls.append(url)
                return {"tree":[{"type":"blob","path":"TR.m3u"}]}
            if "github.com" in url:
                return {"items":[{"full_name":"copy/atlas","private":False,"pushed_at":"2027-01-02","description":"rebuilt daily from iptv-org"},
                    {"full_name":"iptv-org/iptv","private":False,"pushed_at":"2027-01-02"}]+
                    [{"full_name":f"new/tr-iptv-{i}","private":False,"pushed_at":"2027-01-01"} for i in range(12)]}
            return []
        r=collect(fake,dt.date(2027,1,2),registered_projects=known)
        self.assertEqual(len(tree_calls),12)
        self.assertTrue(all("/new/" in u for u in tree_calls))
        inventory={"registered":1,"distinct_catalogue_addresses":1,"sources":[{"project_hint":"github:iptv-org/iptv"}]}
        growth=source_growth_summary(r,inventory)
        self.assertEqual(growth["repository_relation_counts"]["DECLARED_REGISTERED_UPSTREAM_HINT"],1)
        self.assertEqual(growth["repository_relation_counts"]["REGISTERED_PROJECT_HINT"],1)
        self.assertEqual(growth["catalogue_path_relation_counts"]["UNREGISTERED_REPOSITORY_NOT_VERIFIED"],12)
        self.assertEqual(growth["verified_new_sources"],0)

    def test_reviewed_projects_deprioritized_but_remain_in_report(self):
        reviewed={"github:known/turk-" + str(i) for i in range(12)}
        calls=[]
        def fake(url):
            if "/git/trees/" in url:
                calls.append(url)
                return {"tree":[{"type":"blob","path":"TR.m3u","sha":"b"*40}]}
            if "github.com" in url:
                return {"items":[{"full_name":"known/turk-"+str(i),"private":False,
                                  "pushed_at":"2027-01-02","default_branch":"main"} for i in range(12)]
                        + [{"full_name":"other/new","private":False,"pushed_at":"2027-01-01","default_branch":"main"}]}
            return []
        r=collect(fake,dt.date(2027,1,2),reviewed_projects=reviewed)
        self.assertIn("/other/new/",calls[0])
        self.assertEqual(len(calls),12)
        self.assertEqual(r["catalogue_repositories"],13)
        self.assertEqual(r["reviewed_project_priority"]["reviewed_repository_candidates"],12)
        self.assertEqual(r["reviewed_project_priority"]["unreviewed_trees_read"],1)
        self.assertFalse(r["reviewed_project_priority"]["source_or_playback_verified"])
        self.assertEqual(sum(row.get("tree_status")=="NOT_CHECKED_REPO_LIMIT" for row in r["candidates"]),1)

    def test_reviewed_ledger_requires_explicit_platform_and_counts(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"ledger.json"
            ledger={"scope":"catalogue_path_and_public_repository_readme_metadata_only",
                    "reviewed_file_paths":2,"reviewed_repository_count":1,
                    "rows":[{"platform":"github","repo":"Owner/Turk","path":"tr.m3u"},
                            {"platform":"github","repo":"Owner/Turk","path":"tr.m3u8"}]}
            p.write_text(json.dumps(ledger),encoding="utf-8")
            self.assertEqual(reviewed_project_hints(p),{"github:owner/turk"})
            ledger["rows"][0]["platform"]="unknown"
            p.write_text(json.dumps(ledger),encoding="utf-8")
            with self.assertRaises(ValueError):
                reviewed_project_hints(p)
            ledger["rows"][0]["platform"]="github"
            ledger["reviewed_repository_count"]=2
            p.write_text(json.dumps(ledger),encoding="utf-8")
            with self.assertRaises(ValueError):
                reviewed_project_hints(p)

    def test_reviewed_ledger_duplicate_path_cannot_inflate_count(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"ledger.json"
            row={"platform":"github","repo":"Owner/Turk","path":"tr.m3u"}
            data={"scope":"catalogue_path_and_public_repository_readme_metadata_only",
                  "reviewed_file_paths":2,"reviewed_repository_count":1,"rows":[row,dict(row)]}
            p.write_text(json.dumps(data),encoding="utf-8")
            with self.assertRaises(ValueError):
                reviewed_project_hints(p)

    def test_candidate_path_growth_separates_unreviewed_path_from_new_source(self):
        index={"projects":{"github:owner/turk"},"paths":{("github:owner/turk","old.m3u")}}
        report={"candidates":[{"platform":"github","repository":"Owner/Turk","catalogue_paths":["old.m3u","new.m3u"]},
                              {"platform":"gitlab","repository":"Owner/Turk","catalogue_paths":["old.m3u"]}]}
        growth=catalogue_path_growth(report,index)
        self.assertEqual(growth["new_candidate_paths"],2)
        self.assertEqual(growth["new_paths_in_reviewed_repositories"],1)
        self.assertEqual(growth["current_unique_candidate_paths"],3)
        self.assertEqual(growth["cumulative_candidate_paths"],3)
        self.assertEqual(growth["verified_new_sources"],0)
        self.assertFalse(growth["registry_modified"])

    def test_explicit_query_batch_checks_other_terms_without_raising_budget(self):
        day=dt.date(2027,1,2)
        for budget in (MAX_GITHUB_SEARCHES,MAX_GITLAB_SEARCHES):
            first=query_plan(day,budget,0)
            second=query_plan(day,budget,1)
            self.assertEqual(len(first),len(second))
            self.assertEqual(first[0],second[0])
            self.assertTrue(set(first[1:]).isdisjoint(second[1:]))
        self.assertRaises(ValueError,query_plan,day,MAX_GITHUB_SEARCHES,11)
        calls=[]
        def fake(url):
            calls.append(url)
            return {"items":[]} if "github.com" in url else []
        r=collect(fake,day,query_batch=1)
        self.assertEqual(r["query_batch"],1)
        self.assertEqual(r["search_coverage"]["github"]["selected_queries"],list(query_plan(day,MAX_GITHUB_SEARCHES,1)))
        self.assertEqual(len(calls),MAX_GITHUB_SEARCHES+MAX_GITLAB_SEARCHES)

    def test_blob_identity_validates_git_metadata_only(self):
        for platform, field in (("github", "sha"), ("gitlab", "id")):
            for length, prefix in ((40, "git-sha1:"), (64, "git-sha256:")):
                entry = {"type":"blob", "mode":"100644", field:"A" * length}
                self.assertEqual(catalogue_blob_identity(entry, platform), prefix + "a" * length)
            for bad in (None, "", "a" * 39, "g" * 40, "0" * 40, 123):
                self.assertIsNone(catalogue_blob_identity({"type":"blob", field:bad}, platform))
            self.assertIsNone(catalogue_blob_identity({"type":"blob", "mode":"120000", field:"a" * 40}, platform))
            self.assertIsNone(catalogue_blob_identity({"type":"tree", field:"a" * 40}, platform))

    def test_collect_reports_exact_blob_duplicates_across_extensions_and_repos(self):
        def fake(url):
            if "/git/trees/" in url:
                return {"tree":[{"type":"blob","path":"TR.m3u","sha":"a"*40},
                                {"type":"blob","path":"TR.m3u8","sha":"a"*40},
                                {"type":"blob","path":"other.m3u","sha":"b"*40},
                                {"type":"blob","path":"unknown.m3u","sha":"bad"}]}
            if "/repository/tree?" in url:
                return [{"type":"blob","path":"turk.m3u","id":"a"*40},
                        {"type":"blob","path":"turk2.m3u","id":"a"*64},
                        {"type":"blob","path":"unknown.m3u"}]
            if "github.com" in url:
                return {"items":[{"full_name":"sample/tr","private":False,"pushed_at":"2027-01-02","default_branch":"main"}]}
            return [{"path_with_namespace":"sample/turk","visibility":"public","last_activity_at":"2027-01-02",
                     "default_branch":"main"}]
        report = collect(fake, dt.date(2027,1,2))
        summary = report["catalogue_content_identity"]
        self.assertEqual(report["catalogue_paths_found"], 7)
        self.assertEqual(summary["identified_paths"],5)
        self.assertEqual(summary["unidentified_paths"],2)
        self.assertEqual(summary["known_distinct_blob_ids"],3)
        self.assertEqual(summary["exact_duplicate_paths"],2)
        self.assertEqual(summary["duplicate_group_count"],1)
        self.assertEqual(summary["distinct_content_upper_bound"],5)
        self.assertEqual(len(summary["duplicate_groups"][0]["members"]),3)
        self.assertFalse(summary["independence_verified"])
        self.assertFalse(report["playback_verified"])

    def test_conflicting_same_path_blob_ids_are_not_merged(self):
        def fake(url):
            if "/git/trees/" in url:
                return {"tree":[{"type":"blob","path":"TR.m3u","sha":"a"*40},
                                {"type":"blob","path":"TR.m3u","sha":"b"*40},
                                {"type":"blob","path":"TR.m3u8","sha":"a"*40},
                                {"type":"blob","path":"other.m3u","sha":"a"*40,"mode":"120000"},
                                {"type":"blob","path":"unknown.m3u"}]}
            if "github.com" in url:
                return {"items":[{"full_name":"sample/tr","private":False,"pushed_at":"2027-01-02",
                                  "default_branch":"main"}]}
            return []
        r = collect(fake,dt.date(2027,1,2))
        s = r["catalogue_content_identity"]
        self.assertEqual(s["candidate_paths"],4)
        self.assertEqual(s["unidentified_paths"],3)
        self.assertEqual(s["exact_duplicate_paths"],0)
        self.assertEqual(s["distinct_content_upper_bound"],4)
        self.assertIsNone(r["candidates"][0]["catalogue_blob_identities"]["TR.m3u"])

    def test_requires_metadata_endpoints(self):
        for url in ("https://example.com/live.m3u8", "https://api.github.com/repos/a/b/contents/list.m3u",
                    "http://api.github.com/search/repositories", "https://gitlab.com/api/v4/projects/abc/repository/files/movie.m3u8"):
            with self.assertRaises(ValueError):
                read_json(url)

    def test_repo_dedup_and_recent_metadata(self):
        def fake(url):
            if "/git/trees/" in url:
                return {"tree": [{"type": "blob", "path": "TR.m3u"},
                                 {"type": "blob", "path": "streams/individual.m3u8"},
                                 {"type": "blob", "path": "radyo.m3u"},
                                 {"type": "blob", "path": "TR.m3u"}]}
            if "github.com" in url:
                return {"items": [
                    {"full_name": "example/catalogue", "default_branch": "main", "pushed_at": "2026-12-30T00:00:00Z", "private": False},
                    {"full_name": "example/stale", "pushed_at": "2025-01-01T00:00:00Z"},
                    {"full_name": "example/private", "pushed_at": "2026-12-30T00:00:00Z", "private": True},
                ]}
            if "/repository/tree?" in url:
                return [{"type": "blob", "path": "turk.m3u"}, {"type": "blob", "path": "radyo.m3u"}]
            return [{"path_with_namespace": "demo/turk", "last_activity_at": "2026-12-29T00:00:00Z", "visibility": "public"}]
        r = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(r["catalogue_repositories"], 2)
        self.assertEqual(r["catalogue_paths_found"], 2)
        self.assertEqual(r["search_coverage"]["gitlab"]["trees_attempted"], 1)
        self.assertFalse(r["playlist_modified"])
        self.assertFalse(r["playback_verified"])
        self.assertIsNone(r["channel_count"])

    def test_rate_limit_stops_platform_without_retry(self):
        github = []
        def fake(url):
            if "github.com" in url:
                github.append(url)
                raise urllib.error.HTTPError(url, 429, "rate limited", {}, None)
            return []
        r = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(len(github), 1)
        self.assertEqual(r["errors"][0]["http_status"], 429)

    def test_no_unsupported_or_unauthenticated_type(self):
        def fake(url):
            if "github.com" in url:
                return {"items": [{"full_name": "bad/../../x", "pushed_at": "2026-12-30"},
                                  {"full_name": "demo/radio", "pushed_at": "2026-12-30"},
                                  {"full_name": "demo/archived", "pushed_at": "2026-12-30", "archived": True}]}
            return []
        self.assertEqual(collect(fake, dt.date(2027, 1, 2))["catalogue_repositories"], 0)


    def test_all_configured_sources_visible_without_import(self):
        result = configured_inventory(Path(__file__).resolve().parent / "madsc_akilli_kesif.py")
        self.assertGreater(result["registered"], result["legacy_selected"])
        self.assertEqual(result["registered"], len(result["sources"]))
        self.assertEqual(result["registered"], result["legacy_selected"] + result["registered_not_selected"])
        self.assertEqual(result["network_reads"], 0)
        self.assertEqual(result["selection_missing_from_registry"], [])
        self.assertTrue(all("url" not in row for row in result["sources"]))

    def test_registry_parser_never_executes_code(self):
        fixture = ("raise RuntimeError('must not execute')\n"
                   "SOURCES={'TR':'https://example.org/tr.m3u','FR':'https://example.org/fr.m3u'}\n"
                   "def turkish_feed(src): return src in {'TR'}\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scanner.py"
            path.write_text(fixture, encoding="utf-8")
            out = configured_inventory(path)
            self.assertEqual((out["registered"],out["legacy_selected"],out["registered_not_selected"]), (2,1,1))
            path.write_text(fixture.replace("return src in {'TR'}", "return True"), encoding="utf-8")
            with self.assertRaises(ValueError):
                configured_inventory(path)

    def test_malformed_metadata_and_timeout_are_reported(self):
        def fake(url):
            if "github.com" in url:
                return []
            raise TimeoutError("timed out")
        r = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(r["catalogue_repositories"], 0)
        self.assertEqual(len(r["errors"]), MAX_GITLAB_SEARCHES+MAX_GITHUB_SEARCHES)
        self.assertEqual({row["error"] for row in r["errors"]}, {"ValueError", "TimeoutError"})

    def test_gitlab_tree_limit_and_rate_stop(self):
        calls = []
        def fake(url):
            if "github.com" in url:
                return {"items": []}
            if "/repository/tree?" in url:
                calls.append(url)
                raise urllib.error.HTTPError(url, 429, "rate limited", {}, None)
            return [{"path_with_namespace": "demo/sub/turk" + str(i),
                     "last_activity_at": "2027-01-01T00:00:00Z", "visibility": "public",
                     "default_branch": "main"} for i in range(15)]
        out = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(len(calls), 1)
        self.assertIn("demo%2Fsub%2F", calls[0])
        self.assertEqual(sum(row["tree_status"] == "NOT_CHECKED_PLATFORM_STOPPED" for row in out["candidates"]), 14)
        self.assertTrue(out["search_coverage"]["gitlab"]["stopped"])

    def test_gitlab_full_metadata_page_is_partial(self):
        def fake(url):
            if "github.com" in url:
                return {"items": []}
            if "/repository/tree?" in url:
                return [{"type": "blob", "path": "TR.m3u"}] * 100
            return [{"path_with_namespace": "demo/turk", "last_activity_at": "2027-01-01", "visibility": "public"}]
        result = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(result["candidates"][0]["tree_status"], "PARTIAL_METADATA")
        self.assertEqual(result["catalogue_paths_found"], 1)

    def test_time_budget_stops_new_requests(self):
        ticks = iter([0, 0] + [MAX_SCAN_SECONDS+1]*100)
        calls = []
        def fake(url):
            calls.append(url)
            return {"items": []}
        result = collect(fake, dt.date(2027, 1, 2), clock=lambda: next(ticks))
        self.assertEqual(len(calls), 1)
        self.assertTrue(result["time_budget_reached"])

    def test_token_only_to_public_github_metadata(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b'{}'
        gh = "https://api.github.com/search/repositories?q=iptv+is%3Apublic"
        gl = "https://gitlab.com/api/v4/projects?search=iptv"
        with patch("scripts.dynamic_catalogue_sources.urllib.request.build_opener") as opener:
            opener.return_value.open.return_value = response
            response.geturl.return_value = gh
            read_json(gh, github_token="synthetic-token")
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"), "Bearer synthetic-token")
            response.geturl.return_value = gl
            read_json(gl, github_token="synthetic-token")
            req = opener.return_value.open.call_args.args[0]
            self.assertIsNone(req.get_header("Authorization"))
            with self.assertRaises(ValueError):
                read_json("https://api.github.com/search/repositories?q=iptv", github_token="synthetic-token")

    def test_public_only_and_search_budget(self):
        calls = []
        def fake(url):
            if "github.com" in url:
                if "/git/trees/" in url:
                    return {"tree": [{"type": "blob", "path": "TR.m3u"}]}
                calls.append(url)
                return {"items": [{"full_name": "demo/private", "private": True, "pushed_at": "2027-01-01"},
                                  {"full_name": "demo/unknown", "pushed_at": "2027-01-01"},
                                  {"full_name": "demo/public", "private": False, "pushed_at": "2027-01-01"}]}
            return []
        out = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(len(calls), MAX_GITHUB_SEARCHES)
        self.assertEqual(out["catalogue_repositories"], 1)
        self.assertEqual(out["catalogue_paths_found"], 1)
        self.assertTrue(all("is%3Apublic" in x for x in calls))

if __name__ == "__main__":
    unittest.main()
