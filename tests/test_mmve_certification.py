import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from certify_mmve import decision,marks_check
class GateTests(unittest.TestCase):
 def test_marks(self):
  self.assertEqual(marks_check({'step_scheme':[{'method_group':'A','index':1,'marks':2}]},{'A':2}),'PASS')
 def test_duplicate_step(self):
  s={'method_group':'A','index':1,'marks':1}; self.assertEqual(marks_check({'step_scheme':[s,s]},{'A':2}),'FAIL')
 def test_no_promotion(self):
  r={'variant_question':'q','expected_answer':'a'}; a={'pool_sha256':'h','question':'q','original_answer':'a','status':'PASS'}
  self.assertEqual(decision(r,'h',a,{},False)['certification'],'REVIEW')
  self.assertEqual(decision(r,'changed',a,{},False)['legacy_answer_check'],'UNBOUND')
 def test_duplicate(self):
  self.assertEqual(decision({},'h',None,{},True)['certification'],'BLOCKED')
