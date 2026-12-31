import json,os,unittest
from unittest.mock import patch
from pathlib import Path
import news_connector as n
class Reply:
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def read(self,*a):return json.dumps({'articles':[{'title':'Fixture only','description':'Synthetic test snippet, not news.','url':'https://example.test/article','publishedAt':'2026-10-01T10:00:00Z','source':{'name':'Fixture publisher'}}]}).encode()
class Tests(unittest.TestCase):
    def test_gnews(self):
        with patch.dict(os.environ,{'GNEWS_API_KEY':'FAKE_UNIT_TEST_ONLY'}),patch('urllib.request.urlopen',return_value=Reply()) as req:
            a=n.gnews('What has been reported about AI regulation?',6)
            r=req.call_args[0][0];self.assertNotIn('FAKE_UNIT',r.full_url);self.assertIn('AI+regulation',r.full_url);self.assertEqual(r.get_header('X-api-key'),'FAKE_UNIT_TEST_ONLY');self.assertIn('Published: 2026',a[0]['text']);self.assertIn('Fixture publisher',a[0]['text'])
    def test_newsapi(self):
        with patch.dict(os.environ,{'NEWSAPI_KEY':'FAKE_UNIT_TEST_ONLY'}),patch('urllib.request.urlopen',return_value=Reply()) as req:
            self.assertEqual(len(n.newsapi('renewable energy',50)),1);self.assertIn('pageSize=10',req.call_args[0][0].full_url)
    def test_missing_key_no_network(self):
        with patch.dict(os.environ,{},clear=True),patch('urllib.request.urlopen') as req:
            with self.assertRaises(ValueError):n.gnews('AI',6)
            req.assert_not_called()
    def test_empty_query_no_network(self):
        with patch.dict(os.environ,{'GNEWS_API_KEY':'FAKE_UNIT_TEST_ONLY'}),patch('urllib.request.urlopen') as req:
            self.assertEqual(n.gnews('what is the news?',6),[]);req.assert_not_called()
    def test_demo_starters_are_answerable_from_the_guide(self):
        # Exercise the actual offline runtime, not just lexical retrieval. This
        # catches starters whose only retrieved passage is not useful to a reader.
        from chatify import schema
        from chatify.connectors.local_files import LocalFiles
        from chatify.pipeline import Engine
        from chatify.providers import Mock
        from chatify.store import Store
        cfg=schema.load(str(Path(__file__).parent/'app.yaml'))
        lf=LocalFiles({'id':'guide','label':'guide','path':'docs'},str(Path(__file__).parent))
        for q in cfg['app']['examples']:
            self.assertTrue(lf.search(q,6),q)
        engine=Engine(cfg,Store(':memory:'),provider=Mock(cfg))
        expected=['what newsnerd does','does not fetch live news','check a source passage']
        for q,needle in zip(cfg['app']['examples'],expected):
            result=engine.ask('local',engine.store.new_chat('local'),q)
            answer=result['answer']
            self.assertIn(needle,answer.lower(),(q,answer))
            self.assertIn('[1]',answer)
            self.assertNotIn('X-Api-Key',answer)
            self.assertNotIn('01-how-newsnerd-works',answer)
        self.assertNotIn('Free API results are delayed',cfg['app']['footer'])
    def test_all_config_fields(self):
        import yaml
        from chatify.schema import DEFAULTS,validate
        def check(raw,base):
            for key,value in base.items():
                self.assertIn(key,raw)
                if isinstance(value,dict):check(raw[key],value)
        for f in Path(__file__).parent.glob('app*.yaml'):
            raw=yaml.safe_load(f.read_text());merged=validate(raw);check(merged,DEFAULTS)
if __name__=='__main__':unittest.main()
