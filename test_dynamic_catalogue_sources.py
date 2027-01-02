import datetime as dt
import unittest
import urllib.error
from scripts.dynamic_catalogue_sources import collect, read_json, safe_catalog_path


class DynamicCatalogueTests(unittest.TestCase):
    def test_path_filters(self):
        for path in ("tr.m3u", "list/Turkce.m3u8"):
            self.assertTrue(safe_catalog_path(path))
        for path in ("streams/channel.m3u8", "radyo.m3u", "vod/movie.m3u", "../x.m3u", "/x.m3u", "x.ts"):
            self.assertFalse(safe_catalog_path(path))

    def test_requires_metadata_endpoints(self):
        for url in ("https://example.com/live.m3u8", "https://api.github.com/repos/a/b/contents/list.m3u",
                    "http://api.github.com/search/repositories"):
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
            return [{"path_with_namespace": "demo/turk", "last_activity_at": "2026-12-29T00:00:00Z", "visibility": "public"}]
        r = collect(fake, dt.date(2027, 1, 2))
        self.assertEqual(r["catalogue_repositories"], 2)
        self.assertEqual(r["catalogue_paths_found"], 1)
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


if __name__ == "__main__":
    unittest.main()
