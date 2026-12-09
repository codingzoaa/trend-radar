import unittest
from datetime import datetime,timezone,timedelta
from reach_collect import gather,normalize,clean_url,run_cli,plan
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
        calls.clear()
        gather(result,NOW+timedelta(hours=1),call=fake)
        self.assertEqual(calls,[])
    def test_current_search_hints(self):
        args,_=plan(NOW,["Example trend"])["reddit"]
        self.assertIn("2026-12-06",args[2])
        self.assertIn("2026-12-09",args[2])
        self.assertIn("Example trend",args[2])
        self.assertIn("public-web",args)
    def test_scope(self):
        calls=[]
        def fake(args,ch):
            calls.append(ch)
            return {"status":"ok","items":[]}
        self.assertEqual(set(gather({},NOW,call=fake)["channels"]),{"reddit"})
        self.assertEqual(calls,["reddit"])
    def test_install_failure(self):
        def fail(*args):raise AssertionError("must not call")
        r=gather({},NOW,call=fail,installed=False)
        self.assertTrue(all(v["status"]=="INSTALL_FAILED" for v in r["channels"].values()))
if __name__=="__main__":unittest.main()
