import unittest
import hashlib
from unittest.mock import Mock
from scripts.ulusal_head_tani import inspect,classify,historical_rows

class HeadTests(unittest.TestCase):
    def test_status_not_playback(self):
        self.assertEqual(classify(200),"HTTP_OK_HEADERS_ONLY")
        self.assertEqual(classify(403),"ACCESS_FORBIDDEN")
        self.assertEqual(classify(404),"ADDRESS_NOT_FOUND")
        self.assertEqual(classify(302),"REDIRECT_NOT_FOLLOWED")
        self.assertEqual(classify(405),"HEAD_NOT_SUPPORTED")
    def test_only_head_no_body_read(self):
        conn=Mock(); response=conn.getresponse.return_value
        response.status=302; response.getheader.return_value="application/vnd.apple.mpegurl"
        factory=Mock(return_value=conn)
        row={"name":"TEST","host":"example.com","line":1}
        result=inspect(row,["#EXTINF:-1,TEST","https://example.com/test.m3u8"],Mock(return_value=[(2,1,6,"",("8.8.8.8",443))]),factory)
        self.assertEqual(result["classification"],"REDIRECT_NOT_FOLLOWED")
        conn.request.assert_called_once_with("HEAD","/test.m3u8")
        response.read.assert_not_called()
        response.close.assert_called_once()
    def test_query_and_geo_not_requested(self):
        factory=Mock()
        for url in ("https://example.com/a?token=fixture","http://example.com/a"):
            self.assertEqual(inspect({"name":"TEST","host":"example.com","line":1},["#EXTINF:-1,TEST",url],connection=factory)["classification"],"SKIPPED")
        factory.assert_not_called()

    def test_historical_scope_exact_and_hash_bound(self):
        data = b"Kanal,URL\nTRT TEST,https://fixture.trt.com.tr/test.m3u8\n"
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest()
        scope = {"historical_blob":blob,
                 "historical_metadata":[{"name":"TRT TEST","host":"fixture.trt.com.tr"}]}
        rows = historical_rows(scope, data)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]["name"], "TRT TEST")
        with self.assertRaises(ValueError):
            historical_rows(scope, data + b"\n")
        scope["historical_metadata"][0]["name"] = "OTHER"
        with self.assertRaises(ValueError):
            historical_rows(scope, data)
