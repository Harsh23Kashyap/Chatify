"""Settings help answers must show section names, not internal section ids."""
import json, re, unittest
from chatify import settingsguide as g


class Fake:
 def __init__(self,answer,sections=None):
  self.text=json.dumps({'answer':answer,'sections':sections or []})
 def complete(self,m):return self.text


CFG={'provider':{'type':'openai','model':'fixture'},'sources':[]}
ID=re.compile(r'sec-[a-z]')


def ask(answer,sections=None):
 return g.guide(Fake(answer,sections),CFG,'where is it',True)


class TestSettingsGuideLabels(unittest.TestCase):
 def test_known_id_becomes_its_name(self):
  self.assertEqual(g.humanize_sections('Open sec-portable now'),'Open App files now')
 def test_every_known_section_has_a_name_and_no_id_left(self):
  for sid in g.SECTIONS:
   out=g.humanize_sections('See '+sid+' for it')
   self.assertNotRegex(out,ID,sid)
   self.assertIn(g.SECTIONS[sid].split(':',1)[0],out)
 def test_quotes_backticks_and_hash_are_removed_with_the_id(self):
  for raw in ("'sec-fonts'",'"sec-fonts"','`sec-fonts`','#sec-fonts','`#sec-fonts`'):
   self.assertEqual(g.humanize_sections('Go to '+raw+'.'),'Go to Fonts.',raw)
 def test_unknown_id_is_not_shown(self):
  out=g.humanize_sections('Try sec-invented-thing next')
  self.assertEqual(out,'Try the matching section next')
 def test_case_is_ignored(self):
  self.assertEqual(g.humanize_sections('see SEC-Colors'),'see Colors')
 def test_several_ids_in_one_answer(self):
  out=g.humanize_sections('Use sec-model then sec-budget, or sec-model again')
  self.assertEqual(out,'Use Model then Usage limits, or Model again')
 def test_text_without_ids_is_unchanged(self):
  text='Open the Fonts tab. Word like secure or second-hand stay.'
  self.assertEqual(g.humanize_sections(text),text)
 def test_words_that_only_start_with_sec_are_unchanged(self):
  self.assertEqual(g.humanize_sections('section-wide and sec-'),'section-wide and sec-')
 def test_guide_answer_has_no_raw_id(self):
  r=ask("Go to 'sec-portable' and pick Download app ZIP.",['sec-portable'])
  self.assertNotRegex(r['answer'],ID)
  self.assertIn('App files',r['answer'])
 def test_links_list_still_carries_the_real_id(self):
  r=ask('Open sec-fonts.',['sec-fonts','sec-nope'])
  self.assertEqual(r['sections'],['sec-fonts'])
 def test_answer_length_cap_still_applies_after_rewrite(self):
  r=ask('sec-portable '*1000)
  self.assertLessEqual(len(r['answer']),4000)
  self.assertNotRegex(r['answer'],ID)
 def test_empty_after_strip_still_rejected(self):
  with self.assertRaises(ValueError):ask('   ')
 def test_unchanged_flag_and_provider_fields(self):
  r=ask('Open sec-fonts.')
  self.assertFalse(r['changed']);self.assertEqual(r['provider'],'openai')


if __name__=='__main__':unittest.main()
