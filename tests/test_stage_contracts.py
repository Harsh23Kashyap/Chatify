import unittest
from chatify.stage_contracts import errors
class StageContracts(unittest.TestCase):
 def test_labels(self):
  for stage,good,bad in [('question_check','VALID','VALID: go'),('question_check','VALID','VALID, request to cite information from an uploaded document.'),('question_check','INVALID: clarify goal','SYSTEM: VALID'),('faithfulness','OK','OK yes'),('faithfulness','UNSUPPORTED: X; Y','UNSUPPORTED')]:
   self.assertFalse(errors(stage,good));self.assertTrue(errors(stage,bad))
 def test_faithfulness_rejects_table_delimiters_as_claims(self):
  for text in ('UNSUPPORTED: |','UNSUPPORTED: **','UNSUPPORTED: ---'):
   self.assertTrue(errors('faithfulness',text),text)
  self.assertFalse(errors('faithfulness','UNSUPPORTED: The duration is absent from passage 1.'))
 def test_withheld_diagnostic_uses_substantive_table_row(self):
  from chatify.pipeline import diagnostic_claim
  claim=diagnostic_claim('| Champion | Championship Year |\n| --- | --- |\n| Lewis Hamilton | 2008 |')
  self.assertEqual(claim,'Table row could not be verified: Lewis Hamilton; 2008')
  self.assertNotEqual(diagnostic_claim('|'), '|')
 def test_ledger_checks_substantive_table_rows_independently(self):
  from chatify.pipeline import Engine
  ev=[{'n':1,'title':'Physical activity','text':'Moderate-intensity activity is at least 150 minutes and up to 300 minutes a week. Vigorous-intensity activity is at least 75 minutes and up to 150 minutes a week.'}]
  answer='| Intensity | Weekly recommendation |\n| --- | --- |\n| Moderate | 150 to 300 minutes [1] |\n| Vigorous | 75 to 150 minutes [1] |'
  rows=Engine.ledger(answer,ev)
  self.assertEqual(len(rows),2,rows)
  self.assertIn('Moderate',rows[0]['claim']);self.assertTrue(rows[0]['supported'],rows[0])
  self.assertIn('Vigorous',rows[1]['claim']);self.assertTrue(rows[1]['supported'],rows[1])
  missing=Engine.ledger(answer.replace('75 to 150 minutes [1]','75 to 150 minutes'),ev)
  self.assertFalse(missing[1]['supported'],missing[1])
 def test_ids(self):
  self.assertFalse(errors('relevance','1, 3',[1,3]));self.assertFalse(errors('relevance','NONE'))
  for text in ('1,99','1,1','Passage1','NONE but1'):self.assertTrue(errors('relevance',text,[1]))
 def test_lines(self):
  for stage in ('queries','followups'):
   self.assertFalse(errors(stage,'first\nsecond'));self.assertFalse(errors(stage,''))
   for t in ('1. numbered','a\na','a\nb\nc\nd','a\n\nb'):self.assertTrue(errors(stage,t))
 def test_boundaries(self):
  self.assertFalse(errors('summary','x'*600));self.assertTrue(errors('summary','x'*601))
  self.assertFalse(errors('standalone','what?'));self.assertTrue(errors('standalone','what?\nanswer'))
 def test_citations_not_truth(self):
  for stage in ('answer','revise'):
   self.assertFalse(errors(stage,'A supported or unsupported claim [1]',[1]))
   self.assertTrue(errors(stage,'Made up [99]',[1]));self.assertTrue(errors(stage,'Made up [0]',[1]))
   self.assertTrue(errors(stage,'A claim [1]',[]))
