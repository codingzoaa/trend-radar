import unittest
from datetime import datetime,timezone,timedelta
from reach_collect import gather,normalize,clean_url,run_cli,common_topics
NOW=datetime(2026,12,9,tzinfo=timezone.utc)
class TestReach(unittest.TestCase):
    def test_public_fields(self):
        rows=normalize("youtube",[{"title":"test","url":"https://www.youtube.com/watch?v=abcdefghijk&secret=abc","raw":{"view_count":10,"cookie":"SECRET"},"text":"private body"}])
        self.assertEqual(rows[0]["url"],"https://www.youtube.com/watch?v=abcdefghijk")
        self.assertEqual(rows[0]["metrics"],{"views":10})
        self.assertNotIn("raw",rows[0])
        self.assertNotIn("text",rows[0])
    def test_bad_links(self):
        self.assertIsNone(clean_url("youtube","https://youtube.com.evil.test/watch?v=abcdefghijk"))
        self.assertIsNone(clean_url("web","https://user:pass@example.com"))
        self.assertIsNone(clean_url("web","http://127.0.0.1/"))
    def test_cooldown(self):
        calls=[]
        def fake(args,ch):
            calls.append(ch)
            return {"status":"RATE_LIMITED","items":[],"retry_seconds":90000}
        result=gather({},NOW,call=fake)
        self.assertEqual(calls,["reddit"])
        self.assertEqual(result["channels"]["reddit"]["retry_at"],NOW.__add__(timedelta(seconds=90000)).isoformat())
        self.assertEqual(result["channels"]["twitter"]["status"],"SHARED_SEARCH_PAUSED")
        calls.clear()
        gather(result,NOW+timedelta(hours=1),call=fake)
        self.assertEqual(calls,[])
    def test_cross_platform_candidates(self):
        r={"title":"James Webb telescope discovers distant galaxy","url":"https://www.reddit.com/r/space/comments/abc/test/","published_at":(NOW-timedelta(hours=2)).isoformat()}
        x={"title":"James Webb telescope discovers distant galaxy","url":"https://x.com/user/status/123","published_at":(NOW-timedelta(hours=1)).isoformat()}
        ch={"reddit":{"status":"ok","items":[r]},"twitter":{"status":"ok","items":[x]}}
        self.assertEqual(len(common_topics(ch,NOW)["items"]),1)
        x["published_at"]=""
        self.assertEqual(common_topics(ch,NOW)["items"],[])
        x["published_at"]=(NOW-timedelta(hours=2)).isoformat()
        ch["twitter"]["status"]="UPSTREAM_BROKEN"
        self.assertEqual(common_topics(ch,NOW)["items"],[])
    def test_scope(self):
        calls=[]
        def fake(args,ch):
            calls.append(ch)
            return {"status":"ok","items":[]}
        self.assertEqual(set(gather({},NOW,call=fake)["channels"]),{"reddit","twitter"})
        self.assertEqual(calls,["reddit","twitter"])
    def test_install_failure(self):
        def fail(*args):raise AssertionError("must not call")
        r=gather({},NOW,call=fail,installed=False)
        self.assertTrue(all(v["status"]=="INSTALL_FAILED" for v in r["channels"].values()))
if __name__=="__main__":unittest.main()
