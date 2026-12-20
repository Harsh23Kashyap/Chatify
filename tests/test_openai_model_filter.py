import unittest
from unittest.mock import patch
from chatify import providers, schema


class OpenAIModelFilterTests(unittest.TestCase):
    def cfg(self, kind):
        return schema.validate({'provider': {'type': kind, 'model': 'fixture', 'api_key_env': 'CUSTOM_KEY'}})

    def listed(self, kind, ids):
        with patch.object(providers, '_key', return_value='not-real'), patch.object(providers, '_get', return_value={'data': [{'id': i} for i in ids]}):
            return providers.list_models(self.cfg(kind), kind)

    def test_chat_models_kept(self):
        for m in ['gpt-4o-mini', 'gpt-4.1-mini', 'gpt-5-mini', 'gpt-4o', 'o3-mini', 'o4-mini']:
            with self.subTest(m=m):
                self.assertTrue(providers.chat_capable_openai_model(m))

    def test_non_chat_models_removed(self):
        for m in ['tts-1', 'gpt-4o-mini-tts', 'whisper-1', 'gpt-4o-transcribe', 'text-embedding-3-small', 'omni-moderation-latest', 'dall-e-3', 'gpt-image-1', 'gpt-4o-realtime-preview', 'gpt-4o-audio-preview']:
            with self.subTest(m=m):
                self.assertFalse(providers.chat_capable_openai_model(m))

    def test_empty_id_rejected(self):
        self.assertFalse(providers.chat_capable_openai_model(''))
        self.assertFalse(providers.chat_capable_openai_model(None))

    def test_case_insensitive(self):
        self.assertFalse(providers.chat_capable_openai_model('TTS-1-HD'))

    def test_openai_listing_filtered(self):
        self.assertEqual(self.listed('openai', ['tts-1', 'gpt-4.1-mini', 'text-embedding-3-large', 'gpt-4o-mini']), ['gpt-4.1-mini', 'gpt-4o-mini'])

    def test_openai_listing_sorted_unique(self):
        self.assertEqual(self.listed('openai', ['gpt-4o', 'gpt-4o', 'gpt-4.1']), ['gpt-4.1', 'gpt-4o'])

    def test_other_compatible_providers_not_filtered(self):
        for kind in ['openai_compatible', 'deepseek', 'groq', 'openrouter', 'mistral']:
            with self.subTest(kind=kind):
                self.assertEqual(self.listed(kind, ['my-embedding-tuned-chat', 'tts-lab']), ['my-embedding-tuned-chat', 'tts-lab'])

    def test_all_filtered_gives_empty_list(self):
        self.assertEqual(self.listed('openai', ['tts-1', 'whisper-1']), [])


if __name__ == '__main__':
    unittest.main()
