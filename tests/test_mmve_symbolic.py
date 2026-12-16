import unittest
from tutor.mmve_symbolic import parse,verify,Unsupported,x
class SymbolicTests(unittest.TestCase):
 def test_roots(self):
  q='Solve for x: x^2 - 2x - 8 = 0.'
  self.assertTrue(verify(q,'x = 4 or x = -2')[0])
  self.assertFalse(verify(q,'x = 4')[0])
  self.assertFalse(verify(q,'x = 4 or x = -2 or x = 0')[0])
 def test_derivative(self):
  q='Differentiate y=(2x^4+1)/x^2.'
  self.assertTrue(verify(q,'dy/dx=4x-2x^-3')[0])
  self.assertFalse(verify(q,'dy/dx=4x+2x^-3')[0])
 def test_domain(self):
  self.assertEqual(list(parse('x/x')[1]),[0])
  self.assertFalse(verify('Differentiate y=x^2.','dy/dx=2x*(x-1)/(x-1)')[0])
  self.assertTrue(verify('Solve for x: (x^2-1)/(x-1)=2.','x=1')[0] is False)
 def test_unsafe(self):
  for text in ['__import__("os")','x**999','x**x','1/0','x**2**3']:
   with self.assertRaises(Unsupported): parse(text)
 def test_rounding(self):
  self.assertTrue(verify('Solve for x, correct to two decimal places: 2x^2+1=4x.','x=1.71 or x=0.29')[0])
