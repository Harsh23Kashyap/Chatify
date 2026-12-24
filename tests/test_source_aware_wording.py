"""Issues #19 and #13: answer wording must match the configured sources.

A PubMed/arXiv-backed app searches its source itself, so it must not end
answers with an upload-required footer or tell the reader to upload papers
when nothing matched. Upload copy stays correct for local_files apps.
Withheld answers use domain-neutral wording (no "recommendation" leak).
"""
import unittest
from unittest.mock import Mock

from chatify import buildjobs, schema
from chatify.pipeline import Engine
from chatify.store import Store

EV = [{'n': 1, 'id': 'p1', 'title': 'Dark matter paper',
       'text': 'Dark matter self-interaction is constrained by clusters.',
       'year': '2026', 'url': 'fixture:arxiv'}]
UPLOAD_NOTE = 'Answers require relevant PubMed abstracts to be uploaded and indexed.'


def engine(sources, prompt=None, output='Dark matter is constrained. [1]'):
    cfg = schema.validate({
        'provider': {'type': 'openai', 'model': 'gpt-4o-mini'},
        'memory': {'enabled': False},
        'prompt': dict({'revise': False}, **(prompt or {})),
        'sources': sources,
    })
    e = Engine(cfg, Store(':memory:'))
    e._llm_on = lambda key: False
    e.missing_key = lambda: False  # this case is about the answer wording, not the key gate
    e.provider = Mock()
    e.provider.complete.return_value = output
    e.provider.stream.return_value = iter([output])
    e.followups = lambda *a: []
    e.filter_relevant = lambda q, x: x
    return e


class AnswerNoteFooter(unittest.TestCase):
    def ask(self, e):
        e.retrieve = lambda *a, **kw: (EV, {})
        return e.ask('u', e.store.new_chat('u'), 'Dark matter self-interaction?')

    def test_pubmed_app_drops_upload_required_footer(self):
        e = engine([{'id': 'pubmed', 'type': 'pubmed'}],
                   {'answer_note': UPLOAD_NOTE})
        r = self.ask(e)
        self.assertNotIn('uploaded', r['answer'])
        self.assertIn('[1]', r['answer'])

    def test_external_app_keeps_other_footer_sentences(self):
        e = engine([{'id': 'arxiv', 'type': 'arxiv'}],
                   {'answer_note': 'Preprints are not peer reviewed. ' + UPLOAD_NOTE})
        r = self.ask(e)
        self.assertIn('Preprints are not peer reviewed.', r['answer'])
        self.assertNotIn('uploaded', r['answer'])

    def test_local_files_app_keeps_upload_footer(self):
        note = 'Answers require relevant uploaded documents.'
        e = engine([{'id': 'docs', 'type': 'local_files', 'path': 'docs'}],
                   {'answer_note': note})
        r = self.ask(e)
        self.assertIn(note, r['answer'])


class NoEvidenceHint(unittest.TestCase):
    def ask_empty(self, e):
        e.retrieve = lambda *a, **kw: ([], {})
        return e.ask('u', e.store.new_chat('u'), 'Dark matter self-interaction?')

    def test_arxiv_no_results_does_not_say_upload(self):
        e = engine([{'id': 'arxiv', 'type': 'arxiv'}],
                   {'no_evidence': 'I could not find that. Please upload papers on this topic.'})
        r = self.ask_empty(e)
        self.assertNotIn('upload', r['answer'].lower())
        self.assertIn('category', r['answer'].lower())

    def test_arxiv_default_message_gets_query_hint(self):
        e = engine([{'id': 'arxiv', 'type': 'arxiv'}])
        r = self.ask_empty(e)
        self.assertNotIn('upload', r['answer'].lower())
        self.assertIn('search terms', r['answer'].lower())

    def test_local_files_default_message_gets_upload_hint(self):
        e = engine([{'id': 'docs', 'type': 'local_files', 'path': 'docs'}])
        r = self.ask_empty(e)
        self.assertIn('upload', r['answer'].lower())

    def test_custom_clarification_unchanged(self):
        msg = 'Please provide crop, location, soil test and growth stage.'
        e = engine([{'id': 'pubmed', 'type': 'pubmed'}], {'no_evidence': msg})
        r = self.ask_empty(e)
        self.assertEqual(r['answer'], msg)


class WithheldWording(unittest.TestCase):
    def test_uncited_answer_withheld_domain_neutral(self):
        e = engine([{'id': 'arxiv', 'type': 'arxiv'}],
                   output='Dark matter definitely interacts strongly.')
        e.retrieve = lambda *a, **kw: (EV, {})
        r = e.ask('u', e.store.new_chat('u'), 'Dark matter self-interaction?')
        self.assertIn('I could not verify an answer from the retrieved sources.',
                      r['answer'])
        self.assertNotIn('recommendation', r['answer'].lower())


class BuilderPrompt(unittest.TestCase):
    def spec_for(self, confirmed):
        jobs = buildjobs.BuildJobs()
        job = {'brief': 'Astronomy questions', 'confirmed_sources': confirmed,
               'cfg': schema.validate({}), 'parts': {}, 'errors': {},
               'attempts': {}, 'active': set(), 'cancel': False, 'calls': 0}
        seen = {}

        def fake_call(job, instruction, part_system=None):
            seen['instruction'] = instruction
            return dict(schema.DEFAULTS['prompt'])

        jobs._call = fake_call
        jobs._draft_part(job, 'config:prompt',
                         dict(buildjobs.PARTS)['config:prompt'])
        return seen['instruction']

    def test_external_sources_forbid_upload_copy(self):
        instruction = self.spec_for(['pubmed'])
        self.assertNotIn('answers require relevant uploaded documents', instruction)
        self.assertIn('never tell the reader to upload', instruction.lower())

    def test_local_files_may_use_upload_copy(self):
        instruction = self.spec_for(['local_files'])
        self.assertIn('uploaded documents', instruction)


if __name__ == '__main__':
    unittest.main()
