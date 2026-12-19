"""Issue #20: Custom API sources must be registrable manually, and a builder
recommendation that is not saved as a source must say so plainly instead of
silently saving sources: [] while copy claims configured content."""
import json, unittest, yaml
from pathlib import Path
from unittest import mock
from chatify import appbuilder, draftaudit, generators, schema
from chatify.apipicks import complete_drafts

ROOT = Path(__file__).resolve().parents[1]

def pick(service='SEC EDGAR', connector='http_json'):
    return {'name': service, 'service': service,
            'what': 'Company filings and financial statements from the regulator.',
            'reason': 'It provides the primary filing evidence this app answers from.',
            'connector': connector,
            'setup': 'Verify the endpoint and any key requirement in the provider documentation.',
            'caveat': 'Check current quotas and availability before relying on it.',
            'helper': {'brief': 'Draft search helper; endpoint not verified.',
                       'code': generators.code_template('search', '')}}

class BuilderRecommendationTests(unittest.TestCase):
    def test_custom_recommendation_is_plainly_not_configured(self):
        raw = {'sources': [], 'api_suggestions': [pick()],
               'prompt': {'answer_note': 'Answers use the configured Chicago municipal code sections.',
                          'no_evidence': 'I could not find that in the configured Chicago municipal code sections.'},
               'pipeline_prompts': {'text': {'answer': 'Answer from the configured Chicago municipal code sections. Cite each claim with [n].'}}}
        out = complete_drafts(raw)
        self.assertEqual(out['sources'], [])
        status = out['api_suggestions'][0].get('source_status', '')
        self.assertIn('Not configured', status)
        self.assertIn('Custom API', status)
        self.assertNotIn('configured Chicago', out['prompt']['answer_note'])
        self.assertNotIn('configured Chicago', out['prompt']['no_evidence'])
        self.assertNotIn('configured Chicago', out['pipeline_prompts']['text']['answer'])

    def test_known_selected_pick_activates_and_says_configured(self):
        raw = {'sources': [], 'api_suggestions': [pick('Wikipedia', 'wikipedia')]}
        out = complete_drafts(raw)
        self.assertEqual([s['type'] for s in out['sources']], ['wikipedia'])
        self.assertIn('Configured', out['api_suggestions'][0].get('source_status', ''))
        self.assertNotIn('Not configured', out['api_suggestions'][0]['source_status'])

    def test_background_build_does_not_activate_but_says_so(self):
        raw = {'sources': [], 'api_suggestions': [pick('Wikipedia', 'wikipedia')]}
        out = complete_drafts(raw, activate_sources=False)
        self.assertEqual(out['sources'], [])
        self.assertIn('Not configured', out['api_suggestions'][0].get('source_status', ''))

    def test_validate_recomputes_forged_source_status(self):
        forged = pick(); forged['source_status'] = 'Configured and live.'
        result = appbuilder.validate(yaml.safe_dump({'sources': [], 'api_suggestions': [forged]}))
        self.assertIn('Not configured', result['api_suggestions'][0]['source_status'])
        source = {'id': 'sec-edgar', 'label': 'SEC EDGAR', 'type': 'http_json',
                  'url': 'https://data.example.test/search?q={query}', 'results_path': 'results',
                  'fields': {'title': 'title', 'text': 'text', 'url': 'url'}}
        result = appbuilder.validate(yaml.safe_dump({'sources': [source], 'api_suggestions': [pick()]}))
        self.assertIn('Configured', result['api_suggestions'][0]['source_status'])
        self.assertNotIn('Not configured', result['api_suggestions'][0]['source_status'])

    def test_talk_message_says_plainly_no_usable_source_saved(self):
        cfg = schema.validate({}); cfg['provider'].update(type='openai', model='user-model')
        draft = {'sources': [], 'api_suggestions': [pick(), pick('City Code API'), pick('Filings Mirror')]}
        class Fixture:
            def complete(self, messages):
                return json.dumps({'message': 'Draft ready for review.', 'config': draft})
        data = {'consent': True, 'sections': ['sources', 'api_suggestions'],
                'messages': [{'role': 'user', 'content': 'An app answering from company filings'}]}
        result = appbuilder.talk(Fixture(), cfg, data)
        self.assertIn('not saved as a usable source', result['message'])
        saved = yaml.safe_load(result['yaml'])
        self.assertEqual(saved['sources'], [])
        for suggestion in saved['api_suggestions']:
            self.assertIn('Not configured', suggestion['source_status'])

    def test_draft_audit_names_unconfigured_recommendations(self):
        notes = draftaudit.findings({'sources': [], 'api_suggestions': [pick()]})
        self.assertTrue(any('SEC EDGAR' in n and 'not configured' in n for n in notes), notes)

class ManualCustomApiTests(unittest.TestCase):
    def test_http_json_needs_a_real_url(self):
        for url in ('', 'USER_SUPPLIED_URL', 'ftp://example.test/x', 'https://', 'not a url'):
            with self.assertRaises(schema.ConfigError, msg=url):
                schema.validate({'sources': [{'type': 'http_json', 'url': url}]})
        with self.assertRaises(schema.ConfigError):
            schema.validate({'sources': [{'type': 'http_json'}]})

    def test_http_json_header_env_names_validated(self):
        base = {'type': 'http_json', 'url': 'https://api.example.test/search?q={query}'}
        with self.assertRaises(schema.ConfigError):
            schema.validate({'sources': [{**base, 'header_env': {'X-Api-Key': ''}}]})
        cfg = schema.validate({'sources': [{**base, 'header_env': {'X-Api-Key': 'EXAMPLE_API_KEY'}}]})
        self.assertEqual(cfg['sources'][0]['header_env'], {'X-Api-Key': 'EXAMPLE_API_KEY'})

    def test_manual_template_shape_registers_and_searches(self):
        # The exact shape the Configuration "Add Custom API source" form saves
        # (blank header_env entry pruned) must validate and run as a source.
        cfg = schema.validate({'sources': [{'id': 'custom-api-1', 'label': 'Custom API',
            'type': 'http_json', 'url': 'https://api.example.test/search?q={query}&limit={k}',
            'results_path': 'results', 'fields': {'title': 'title', 'text': 'text', 'url': 'url'}}]})
        from chatify.connectors.http_json import HttpJson
        payload = json.dumps({'results': [{'title': 'Filing', 'text': 'Revenue rose.', 'url': 'https://example.test/1'}]}).encode()
        class Reply:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return payload
        with mock.patch('chatify.connectors.http_json.urllib.request.urlopen', return_value=Reply()) as opened:
            items = HttpJson(cfg['sources'][0]).search('acme revenue', 3)
        self.assertIn('q=acme%20revenue', opened.call_args[0][0].full_url)
        self.assertEqual([(i['title'], i['text']) for i in items], [('Filing', 'Revenue rose.')])

    def test_manual_and_builder_ui_offer_custom_api_add(self):
        configstate = (ROOT / 'chatify/web/configstate.js').read_text()
        self.assertIn('Add Custom API source', configstate)
        self.assertIn("type:'http_json'", configstate)
        self.assertIn('source_status', configstate)
        builder = (ROOT / 'chatify/web/appbuilder.js').read_text()
        self.assertIn('Add proposed Custom API source', builder)
        self.assertIn('source_status', builder)

if __name__ == '__main__':
    unittest.main()
