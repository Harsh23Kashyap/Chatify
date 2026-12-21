import unittest
from unittest.mock import Mock
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

WITHHELD = "I could not verify an answer from the retrieved sources."


class WithheldAnswerText(unittest.TestCase):
    """A displayed answer that the support check calls unsupported must not carry
    the model's own prose. The 2026-12-19 demo review saw a product question
    answered with research-template lines such as "No recommendation is
    provided", which the model wrote, not the app."""

    def engine(self):
        cfg = schema.validate({'sources': [{'type': 'local_files', 'path': '/tmp/liveapp/docs', 'label': 'Guide'}]})
        cfg['_dir'] = '/tmp/liveapp'
        e = Engine(cfg, Store(':memory:'))

        class Duo:
            def search(self, q, k):
                return [{'id': '1', 'title': 'About Chatify',
                         'text': 'Chatify answers only from the sources you give it.',
                         'url': 'u1', 'authors': [], 'year': '', 'venue': '', 'source': 'Guide', 'score': 1.0}]
        e.connectors = {'Guide': Duo()}
        e.provider = Mock()
        e.provider.stream.return_value = iter(['No recommendation is provided. The tool is fine [1].'])
        e.provider.complete.return_value = 'No recommendation is provided. The tool is fine [1].'
        e.check_support = Mock(return_value='The claim is not supported by the passage.')
        return e

    def test_unsupported_model_prose_is_replaced_by_the_app_text(self):
        e = self.engine()
        done = [d for k, d in e.ask_stream('local', e.store.new_chat('local'), 'How are answers cited?') if k == 'done'][0]
        answer = done.get('answer') or ''
        self.assertNotIn('No recommendation is provided', answer)
        self.assertIn(WITHHELD, answer)

    def test_a_check_that_could_not_run_keeps_the_answer(self):
        e = self.engine()
        e.check_support = Mock(return_value='Note: the support check could not be completed; support was not verified.')
        done = [d for k, d in e.ask_stream('local', e.store.new_chat('local'), 'How are answers cited?') if k == 'done'][0]
        answer = done.get('answer') or ''
        self.assertIn('No recommendation is provided', answer)
        self.assertIn('support was not verified', answer)


if __name__ == '__main__':
    unittest.main()
