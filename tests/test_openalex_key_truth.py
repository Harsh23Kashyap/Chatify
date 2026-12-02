import unittest
from chatify import apiterms


class OpenAlexKeyTruthTests(unittest.TestCase):
    def attached(self, name='OpenAlex'):
        return apiterms.attach({'service': name})

    def test_key_required_true(self):
        self.assertIs(self.attached()['key_required'], True)

    def test_terms_say_key_needed(self):
        self.assertIn('needs a free api key', self.attached()['terms'].lower())

    def test_terms_still_verified_and_sourced(self):
        s = self.attached()
        self.assertTrue(s['terms_verified'])
        self.assertTrue(s['terms_source'].startswith('https://developers.openalex.org'))

    def test_key_url_kept(self):
        self.assertEqual(self.attached()['key_url'], 'https://openalex.org/settings/api')

    def test_lowercase_name_matches(self):
        self.assertIs(self.attached('openalex')['key_required'], True)

    def test_name_field_matches(self):
        self.assertIs(apiterms.attach({'name': 'OpenAlex'})['key_required'], True)

    def test_model_written_false_is_overridden(self):
        s = apiterms.attach({'service': 'OpenAlex', 'key_required': False})
        self.assertIs(s['key_required'], True)

    def test_keyless_sources_stay_keyless(self):
        for name in ['Wikipedia', 'arXiv', 'Crossref']:
            with self.subTest(name=name):
                self.assertIs(self.attached(name)['key_required'], False)

    def test_connector_requires_key_matches_catalog(self):
        from chatify.connectors import open_sources
        import inspect
        self.assertIn('needs a free API key', inspect.getsource(open_sources.OpenAlex))

    def test_unknown_service_has_no_key_claim(self):
        self.assertNotIn('key_required', apiterms.attach({'name': 'Some Random API'}))


if __name__ == '__main__':
    unittest.main()
