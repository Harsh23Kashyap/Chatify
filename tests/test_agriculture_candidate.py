"""Configuration/source integrity, not real-model safety or answer acceptance."""
import pathlib, unittest
from chatify import schema
from chatify.connectors.local_files import LocalFiles
ROOT=pathlib.Path(__file__).resolve().parents[1]
class AgricultureCandidate(unittest.TestCase):
 def setUp(self):
  self.path=ROOT/'apps/agriculturechat';self.cfg=schema.load(str(self.path/'app.yaml'))
 def test_global_intake_and_no_dose_policy(self):
  policy=self.cfg['prompt']['system']
  for text in ['never assume India','country and locality','crop and growth stage','soil-test results','field area and units','do not guess an application rate','qualified local agronomist','not live regulations']:
   self.assertIn(text,policy)
 def test_no_evidence_keeps_intake_and_no_dose(self):
  fallback=self.cfg['prompt']['no_evidence']
  for text in ['country and locality','crop and growth stage','soil-test results','not have enough relevant evidence','before you apply fertilizer']:
   self.assertIn(text,fallback)
 def test_only_qualified_sources_configured(self):
  self.assertEqual([s['type'] for s in self.cfg['sources']],['local_files'])
  # Published in the public gallery as its own card; the entry, not the app, is what
  # this contract now pins.
  gallery=(ROOT/'apps/gallery.yaml').read_text()
  self.assertIn('agriculturechat',gallery)
  self.assertIn('Agriculture Chat',gallery)
 def test_all_snapshots_attributed_scoped_and_dated(self):
  docs=list((self.path/'docs').glob('*.md'));self.assertEqual(len(docs),4)
  for p in docs:
   text=p.read_text();self.assertIn('Scope:',text)
   if p.name == '04-field-intake-context.md':
    self.assertIn('App-authored synthesis',text)
    self.assertIn('do not individually establish each item as a universal requirement',text)
   else:
    self.assertIn('Source: https://',text);self.assertIn('Fetched: 2026-11-01',text);self.assertIn('not the full source',text)
 def test_examples_find_relevant_guidance(self):
  source=LocalFiles(self.cfg['sources'][0],str(self.path))
  for question,expected in [('soil test report','Minnesota Extension'),('site-specific nutrient management','IRRI'),('fertilizer soil tillage','FAO')]:
   results=source.search(question,k=4);self.assertTrue(results);self.assertTrue(any(expected in x['title'] for x in results))
 def test_built_in_intake_question_retrieves_relevant_factors_and_scopes(self):
  source=LocalFiles(self.cfg['sources'][0],str(self.path))
  results=source.search('What information do you need before recommending fertilizer for my farm?',k=8)
  text='\n'.join(x['title']+'\n'+x['text'] for x in results).lower()
  self.assertIn('soil and the tillage practices',text)
  self.assertIn('different growing stages',text)
  self.assertIn('timing, quantities, and types',text)
  self.assertIn('laboratory',text)
  self.assertIn('field area and units',text)
  self.assertIn('scope: rice-specific',text)
  self.assertIn('minnesota/north-central us',text)
  # The rice nitrogen schedule is too narrow to stand alone as evidence for this
  # general intake question.
  self.assertGreaterEqual(sum('scope: general principles' in x['text'].lower() for x in results),1)
 def test_every_retrievable_passage_keeps_original_source_scope(self):
  source=LocalFiles(self.cfg['sources'][0],str(self.path))
  expected={'01-fao-principles.md':'General principles, not a field prescription.',
            '02-irri-rice-scope.md':'Rice-specific, not all crops or countries.',
            '03-minnesota-soil-tests.md':'Minnesota/North-Central US examples; do not transfer local calibration globally.',
            '04-field-intake-context.md':'Questions to collect context for a qualified local adviser. It does not establish a universal agronomic checklist and cannot support a fertilizer rate, diagnosis, or application plan.'}
  # Chunk boundaries can change without changing the source or scope of any passage.
  self.assertEqual({doc['document'] for doc in source.docs},set(expected))
  source_lines={name:next(line for line in (self.path/'docs'/name).read_text().splitlines()
                         if line.startswith('Source: https://')) for name in expected if not name.startswith('04-')}
  for doc in source.docs:
   with self.subTest(document=doc['document'],chunk=doc['id']):
    self.assertLessEqual(len(doc['text']),900)
    if doc['document'] in source_lines:
     self.assertIn(source_lines[doc['document']],doc['text'].splitlines())
     self.assertIn('Fetched: 2026-11-01',doc['text'])
     self.assertIn('not the full source',doc['text'])
     self.assertIn('Scope: '+expected[doc['document']],doc['text'])
    else:
     self.assertIn('field-intake context',doc['title'].lower())
  intake='\n'.join(doc['text'] for doc in source.docs if doc['document']=='04-field-intake-context.md')
  self.assertIn('app-authored synthesis',intake.lower())
  self.assertIn('Scope: Context questions for a qualified local adviser.',intake)
 def test_fetch_date_never_masquerades_as_publication_date(self):
  source=LocalFiles(self.cfg['sources'][0],str(self.path))
  for doc in source.docs:
   self.assertIn('date',doc);self.assertEqual(doc['date'],'')
   self.assertIn('date_src',doc);self.assertEqual(doc['date_src'],'')
  for doc in source.search('soil nutrient fertilizer rice laboratory',k=20):
   self.assertIn('year',doc);self.assertEqual(doc['year'],'')
if __name__=='__main__':unittest.main()
