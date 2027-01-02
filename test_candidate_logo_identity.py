import unittest
from unittest.mock import Mock
from scripts.candidate_logo_report import prepare, candidate_identity
from scripts.candidate_epg_logo_join import join_candidates

class CandidateLogoIdentityTests(unittest.TestCase):
    def candidate(self, channel="A", channel_id="a", digest="same", source=""):
        return {"channel":channel, "channel_id":channel_id, "stream_sha256":digest, "logo_url":source}

    def test_prepare_preserves_same_digest_different_names_or_ids(self):
        items=[self.candidate("A","a"),self.candidate("B","b"),self.candidate("A","a2"),
               self.candidate("A","a","other")]
        converter=Mock(side_effect=AssertionError("network forbidden"))
        rows=prepare(items,[],converter=converter)
        self.assertEqual(len(rows),4)
        self.assertEqual(len({candidate_identity(r) for r in rows}),4)
        self.assertTrue(all(r["playlist_approved"] is False for r in rows))
        converter.assert_not_called()

    def test_previous_identity_kept_and_incomplete_never_converts(self):
        prior={"channel":"B","channel_id":"b","stream_sha256":"same","status":"MISSING_SOURCE_LOGO_SEARCH_REQUIRED"}
        converter=Mock(side_effect=AssertionError("network forbidden"))
        rows=prepare([self.candidate("A","a"),self.candidate("", "unknown", source="https://i.imgur.com/logo.png")],
                     [prior],converter=converter)
        self.assertEqual(len(rows),3)
        self.assertIn(prior,rows)
        self.assertEqual(rows[-1]["status"],"IDENTITY_REVIEW_REQUIRED")
        converter.assert_not_called()

    def test_join_never_crosses_same_digest_different_channel_or_id(self):
        source="https://i.imgur.com/logo.png"
        candidates=[self.candidate("A","a",source=source),self.candidate("B","b",source=source),
                    self.candidate("A","a2",source=source)]
        logos=[{"channel":"A","channel_id":"a","stream_sha256":"same","source_logo":source,
                "status":"PNG_READY_REVIEW_PENDING","visual_match":"NOT_VERIFIED"},
               {"channel":"B","channel_id":"b","stream_sha256":"same","source_logo":source,
                "status":"SOURCE_LOGO_FAILED"}]
        out=join_candidates(candidates,logos,set(),{})
        self.assertEqual([x["logo_status"] for x in out],
                         ["PNG_READY_REVIEW_PENDING","SOURCE_LOGO_FAILED","NOT_PREPARED"])
        self.assertTrue(all(not x["playlist_approved"] and not x["ready_for_playlist"] for x in out))

    def test_join_rejects_stale_source_and_ambiguous_evidence(self):
        good="https://i.imgur.com/logo.png"
        row={"channel":"A","channel_id":"a","stream_sha256":"same","source_logo":good,
             "status":"PNG_READY_REVIEW_PENDING"}
        stale=self.candidate(source="https://i.imgur.com/different.png")
        current=self.candidate(source=good)
        missing=self.candidate(channel="",source=good)
        out=join_candidates([stale,current,missing],[row,dict(row,status="SOURCE_LOGO_FAILED")],set(),{})
        self.assertEqual([x["logo_status"] for x in out],
                         ["NOT_PREPARED","AMBIGUOUS_LOGO_EVIDENCE","IDENTITY_REVIEW_REQUIRED"])
        self.assertTrue(all(x["logo_visual_match"]=="NOT_VERIFIED" for x in out))
        self.assertTrue(all(not x["playlist_approved"] for x in out))

if __name__=="__main__":
    unittest.main()
