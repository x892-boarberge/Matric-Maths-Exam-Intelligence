import unittest
from tutor.mmve_extended import verify
class TestExtended(unittest.TestCase):
 def test_sum(self):
  q='The first term of an arithmetic series is 10. Its common difference is 3, and it contains 13 terms. Calculate its sum.'
  self.assertTrue(verify(q,'S_13 = 364')[0]); self.assertFalse(verify(q,'S_13 = 365')[0])
 def test_gradient(self):
  q='Triangle ACD has A in quadrant II, C(-18;0), D(6;-9), and B(-2;-6) on DC. Calculate the gradient of DC.'
  self.assertTrue(verify(q,'m_DC = -3/8')[0]); self.assertFalse(verify(q,'m_DC = 3/8')[0])
  with self.assertRaises(ValueError): verify(q.replace('B(-2;-6)','B(-2;-5)'),'m_DC = -3/8')
 def test_finance(self):
  q='A savings deposit of R5275 earns 4.2% p.a., compounded quarterly, for 1 years. Calculate the accumulated amount.'
  self.assertTrue(verify(q,'A=R5500.06')[0]); self.assertFalse(verify(q,'A=R5500.07')[0])
 def test_trig(self):
  q='For g(x)=cos(2 x)+1, write down the period.'
  self.assertTrue(verify(q,'period=180 degrees')[0]); self.assertFalse(verify(q,'period=360 degrees')[0])
 def test_unknown(self):
  with self.assertRaises(ValueError): verify('Prove triangles similar','yes')
