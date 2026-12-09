import unittest
from datetime import datetime,timezone,timedelta
from global_top import make_top,same
NOW=datetime(2026,12,9,0,0,tzinfo=timezone.utc)
AT=NOW.isoformat()
def sample():
    return {"complete":True,"observed_at":AT,"trends":{"US":{"status":"ok","items":[{"title":"James Webb telescope discovers distant galaxy","url":"https://trends.google.com/trending?geo=US","published":AT,"traffic":"20K+"}]}},"videos":{"abcdefghijk":{"title":"Latest music release","url":"https://www.youtube.com/watch?v=abcdefghijk","views":1234,"published_at":AT}},"country_charts":{"US":[{"status":"ok","category":"음악","entries":[{"id":"abcdefghijk","rank":1}]}]}}
def social():
    return {"channels":{"reddit":{"status":"ok","data_at":AT,"items":[{"title":"James Webb telescope discovers distant galaxy","url":"https://www.reddit.com/r/space/comments/abc/test","published_at":AT,"metrics":{"score":50}}]},"twitter":{"status":"UPSTREAM_BROKEN","items":[]}}}
class Top20Tests(unittest.TestCase):
    def test_cross_source(self):
        r=make_top(sample(),social(),NOW)
        self.assertEqual(r["items"][0]["sources"],["Google Trends","Reddit"])
        self.assertEqual(r["items"][0]["kind"],"복수 플랫폼 언급")
        self.assertNotIn("X",r["sources"])
        self.assertEqual(r["items"][1]["sources"],["YouTube"])
    def test_old_and_unknown_dates(self):
        s=social();s["channels"]["reddit"]["items"][0]["published_at"]=""
        r=make_top(sample(),s,NOW)
        self.assertEqual(r["sources"]["Reddit"]["eligible"],1)
        self.assertTrue(any("게시 시각 미확인" in g["kind"] for g in r["items"]))
        s=social();s["channels"]["reddit"]["data_at"]=(NOW-timedelta(hours=25)).isoformat()
        self.assertEqual(make_top(sample(),s,NOW)["sources"]["Reddit"]["eligible"],0)
        self.assertEqual(make_top(sample(),{},NOW+timedelta(hours=4))["items"],[])
    def test_reddit_reservation(self):
        v=sample()
        v["trends"]["US"]["items"]=[{"title":"topic "+str(i),"url":"https://trends.google.com/trending?geo=US","published":AT} for i in range(25)]
        s=social();s["channels"]["reddit"]["items"][0]["published_at"]=""
        r=make_top(v,s,NOW)
        self.assertEqual(len(r["items"]),20)
        self.assertTrue(any("Reddit" in g["sources"] for g in r["items"]))
        s["channels"]["reddit"]["items"][0]["published_at"]="2020-01-01"
        self.assertEqual(make_top(v,s,NOW)["sources"]["Reddit"]["eligible"],0)
    def test_cap_and_dedupe(self):
        v=sample();v["trends"]["US"]["items"]=[{"title":"topic "+str(i),"url":"https://trends.google.com/trending?geo=US","published":AT} for i in range(25)]
        r=make_top(v,{},NOW)
        self.assertEqual(len(r["items"]),20)
        self.assertFalse(same("new science story","new popular story"))
    def test_untrusted_url(self):
        s=social();s["channels"]["reddit"]["items"][0]["url"]="https://reddit.com.example.org/fake"
        self.assertEqual(make_top(sample(),s,NOW)["sources"]["Reddit"]["eligible"],0)
if __name__=="__main__":unittest.main()
