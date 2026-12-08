import unittest
from datetime import datetime,timezone,timedelta
from reach_collect import gather,normalize,clean_url,run_cli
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
            return {"status":"RATE_LIMITED" if ch=="web" else "ok","items":[],"retry_seconds":90000}
        old={"channels":{"youtube":{"status":"PLATFORM_BLOCKED"},"bilibili":{"status":"RATE_LIMITED","retry_at":(NOW+timedelta(hours=2)).isoformat()}}}
        result=gather(old,NOW,call=fake)
        self.assertNotIn("youtube",calls)
        self.assertNotIn("bilibili",calls)
        self.assertNotIn("reddit",calls)
        self.assertEqual(result["channels"]["web"]["retry_at"],(NOW+timedelta(seconds=90000)).isoformat())
        self.assertEqual(result["channels"]["twitter"]["status"],"SHARED_SEARCH_PAUSED")
    def test_install_failure(self):
        def fail(*args):raise AssertionError("must not call")
        r=gather({},NOW,call=fail,installed=False)
        self.assertTrue(all(v["status"]=="INSTALL_FAILED" for v in r["channels"].values()))
if __name__=="__main__":unittest.main()
