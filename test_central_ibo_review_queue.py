import unittest
from scripts.central_ibo_review_queue import prepare

class IboIncelemeKuyruguTesti(unittest.TestCase):
    def test_adaylar_onaysiz_ve_tekrarsizdir(self):
        raw={"candidate_results":[
            {"channel":"TRT","stream_sha256":"abc","epg_pilot_status":"PILOT_MATCH_WITH_PROGRAMMES","logo_status":"PNG_READY_REVIEW_PENDING","playlist_approved":True,"ready_for_playlist":True},
            {"channel":"TRT","stream_sha256":"abc","ready_for_playlist":True},
            {"channel":"TRT","stream_sha256":"def"}]}
        rows,status=prepare(raw)
        self.assertEqual(len(rows),2)
        self.assertEqual(status,"ADAY_LISTESI_OKUNDU")
        self.assertTrue(all(x["ready_for_playlist"]=="HAYIR" for x in rows))
        self.assertTrue(all(x["user_decision"]=="ONAY_BEKLIYOR" for x in rows))
        self.assertTrue(all(x["sweden_ibo_status"]=="NOT_DEVICE_VERIFIED" for x in rows))
    def test_sha_olmadan_ayni_adli_farkli_adaylar_korunur(self):
        rows,status=prepare({"candidate_results":[{"channel":"TRT"},{"channel":"TRT"}]})
        self.assertEqual(len(rows),2)
        self.assertEqual(status,"ADAY_LISTESI_OKUNDU")

    def test_ayni_url_ve_ad_farkli_kimlikler_korunur(self):
        raw={"candidate_results":[
            {"channel":"TRT", "stream_sha256":"abc", "channel_id":"trt1"},
            {"channel":"TRT", "stream_sha256":"abc", "channel_id":"trt2"},
            {"channel":"TRT", "stream_sha256":"abc", "channel_id":"trt1"},
            {"channel":"TRT", "stream_sha256":"abc"},
            {"channel":"TRT 1080P FHD", "stream_sha256":"abc", "channel_id":"trt1"},
            {"channel":"TRT", "stream_sha256":"def", "channel_id":"trt1"},
        ]}
        rows,status=prepare(raw)
        self.assertEqual(len(rows),5)
        self.assertEqual([x["channel_id"] for x in rows],["trt1","trt2","","trt1","trt1"])
        self.assertTrue(all(x["ready_for_playlist"]=="HAYIR" for x in rows))

    def test_ad_bilinmiyorsa_ayni_url_tek_kayit_sayilmaz(self):
        rows,_=prepare({"candidate_results":[{"stream_sha256":"abc"},{"stream_sha256":"abc"}]})
        self.assertEqual(len(rows),2)

    def test_eksik_kanit_uydurulmaz(self):
        self.assertEqual(prepare(None),([],"KAYNAK_KANITI_YOK"))

if __name__=="__main__":
    unittest.main()
