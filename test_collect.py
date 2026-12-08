import unittest
from datetime import datetime,timezone
from collect import evaluate, collect, CollectionError, secs
class Test(unittest.TestCase):
    def test_candidate(self):
        e=[{"views":200000,"average_views_per_hour":5000}]
        k=[{"views":10000}]
        self.assertTrue(evaluate("x",e,k,False)["status"].startswith("선점 후보"))
        self.assertIsNone(evaluate("x",e,[],False)["score"])
        self.assertIsNone(evaluate("x",e,k,True)["score"])
        self.assertIsNone(evaluate("x",e,[{"views":50000}],False)["score"])
    def test_empty_complete(self):
        def fetch(r,p): return {"items":[]}
        result=collect(fetch,[["x","x","x",["x"],["x"]]],datetime.now(timezone.utc))
        self.assertTrue(result["complete"])
        self.assertIsNone(result["topics"][0]["score"])
    def test_api_error(self):
        def fetch(r,p): raise CollectionError("failed")
        with self.assertRaises(CollectionError):
            collect(fetch,[["x","x","x",["x"],["x"]]],datetime.now(timezone.utc))
    def test_duration(self): self.assertEqual(secs("PT2M15S"),135)
if __name__=="__main__": unittest.main()
