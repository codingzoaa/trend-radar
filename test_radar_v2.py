import unittest
import os
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from radar_v2 import growth, snapshot, topic_days, video, short_recent, run, REGIONS, reddit, reddit_ready
NOW=datetime(2026,12,8,15,0,tzinfo=timezone.utc)
ID="abcdefghijk"
def sample():
    return {"id":ID,"snippet":{"title":"A recent video","publishedAt":(NOW-timedelta(hours=2)).isoformat(),"channelTitle":"Example","channelId":"channel-id"},"contentDetails":{"duration":"PT50S"},"statistics":{"viewCount":"200000","likeCount":"20"}}
def fetch(resource,p):
    if resource=="channels": return {"items":[{"id":"channel-id","statistics":{"subscriberCount":"10000","hiddenSubscriberCount":False}}]}
    if resource=="search": return {"items":[{"id":{"videoId":ID}}]}
    if resource=="videos": return {"items":[sample()]}
    raise AssertionError(resource)
class TestV2(unittest.TestCase):
    @patch.dict(os.environ,{},clear=True)
    @patch("radar_v2.read_json")
    def test_reddit_requires_approval(self,read):
        self.assertEqual(reddit()["status"],"공식 API 승인 확인 필요")
        read.assert_not_called()
    @patch.dict(os.environ,{"REDDIT_API_APPROVED":"1","REDDIT_CLIENT_ID":"test-id","REDDIT_CLIENT_SECRET":"test-secret","REDDIT_USERNAME":"test-user"},clear=True)
    @patch("radar_v2.read_json")
    def test_reddit_oauth_hot(self,read):
        read.side_effect=[{"access_token":"test-token"},{"data":{"children":[{"data":{"title":"Example","permalink":"/r/popular/comments/abc/test/","score":123,"num_comments":8,"subreddit":"popular","created_utc":NOW.timestamp()}},{"data":{"title":"Deleted","permalink":"/r/popular/comments/def/test/","selftext":"[deleted]"}}]}}]
        r=reddit()
        self.assertEqual(r["status"],"ok")
        self.assertEqual(len(r["items"]),1)
        self.assertEqual(r["items"][0]["score"],123)
        self.assertEqual(r["items"][0]["published_at"],NOW.isoformat())
        self.assertIn("by /u/test-user",read.call_args_list[0].args[1]["User-Agent"])
        self.assertEqual(read.call_args_list[1].args[1]["Authorization"],"Bearer test-token")
    def test_parse(self):
        x=video(sample())
        self.assertEqual(x["views"],200000)
        self.assertEqual(x["duration_seconds"],50)
        self.assertTrue(short_recent(x,NOW))
    def test_growth(self):
        hist=[{"at":(NOW-timedelta(hours=2)).isoformat(),"views":{ID:100000}}]
        self.assertEqual(growth(hist,ID,NOW,200000)["per_hour"],50000)
        self.assertIsNone(growth([],ID,NOW,200000))
        self.assertIsNone(growth(hist,ID,NOW,None))
    def test_retention(self):
        hist=[{"at":(NOW-timedelta(days=30)).isoformat(),"views":{ID:1}}]
        self.assertEqual(len(snapshot(hist,{ID:video(sample())},NOW)),1)
    def test_calendar(self):
        feed={"US":{"status":"ok","items":[{"title":"test"}]}}
        h=topic_days({},NOW,feed)
        self.assertEqual(list(h.values())[0]["US"],["test"])
        self.assertEqual(topic_days(h,NOW,feed),h)
    @patch("radar_v2.fixed",return_value=[])
    @patch("radar_v2.trends",return_value=[])
    @patch("radar_v2.reddit",return_value={"status":"disabled","items":[]})
    def test_raw_and_approved(self,*mocks):
        r=run(fetch,{},NOW,True,False)
        self.assertEqual(r["search_usage"]["calls"],4)
        self.assertEqual(r["topics"],[])
        self.assertNotIn("x",r["external"])
        self.assertEqual(r["videos"][ID]["subscribers"],10000)
        self.assertNotIn("views_per_subscriber",r["videos"][ID])
        self.assertEqual(set(r["discovery"]),set(REGIONS))
        self.assertEqual(r["country_charts"]["US"][0]["entries"][0]["rank"],1)
        later=NOW+timedelta(hours=1)
        # change only observation clock; mocked published date stays eligible
        r2=run(fetch,r,later,False,True)
        self.assertEqual(r2["videos"][ID]["views_per_subscriber"],20)
        self.assertTrue(r2["videos"][ID]["breakout"])
        self.assertEqual(r2["videos"][ID]["growth"]["delta"],0)
        self.assertEqual(r2["search_usage"]["calls"],4)
if __name__=="__main__": unittest.main()
