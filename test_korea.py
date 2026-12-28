import unittest
import korea

class KoreanSources(unittest.TestCase):
    def test_index(self):
        raw=b'<a href="/hot/123">A &amp; B</a><a href="/hot/123#c">4</a>'
        self.assertEqual(korea.parse('더쿠',raw),[['A & B','https://theqoo.net/hot/123']])

    def test_feed(self):
        raw=b'<rss><item><title>A</title><link>https://www.yna.co.kr/view/123</link><media url="x?a=b&feature=y"/></item><item><link>https://example.com/</link><title>B</title></item></rss>'
        self.assertEqual(korea.parse('연합뉴스',raw),[['A','https://www.yna.co.kr/view/123']])
