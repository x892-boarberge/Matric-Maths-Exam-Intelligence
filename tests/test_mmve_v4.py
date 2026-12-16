import unittest
from tutor.mmve_v4 import verify, relation, answer_set
from tutor.mmve_symbolic import Unsupported
class StrictTests(unittest.TestCase):
    def test_inequality(self):
        q='Solve x^2 + 0x - 9 > 0'
        self.assertTrue(verify(q,'x < -3 or x > 3')[0])
        for a in ['x <= -3 or x > 3','x > 3','x < -3 or x > 2','-3 < x < 3']:
            self.assertFalse(verify(q,a)[0])
    def test_hole(self):
        q='Solve the inequality: (x-1)/(x-1)>0.'
        self.assertTrue(verify(q,'x<1 or x>1')[0])
        self.assertFalse(verify(q,'x<2 or x>=2')[0])
    def test_roots(self):
        q='Solve for x: (x - 11)(x - 2) = 0'
        self.assertTrue(verify(q,'x = 11 or x = 2')[0])
        self.assertFalse(verify(q,'x = 11')[0])
        self.assertFalse(verify(q,'x = 11 or x = 2 or x = 0')[0])
    def test_rounding(self):
        q='Solve for x: 2x^2 - 10x + 9 = 0 (2 dp)'
        self.assertTrue(verify(q,'x = 3.82 or x = 1.18')[0])
        self.assertFalse(verify(q,'x = 3.81 or x = 1.18')[0])
    def test_pattern(self):
        q='Consider the quadratic number pattern -10; -3; 2; ... Write down T_4.'
        self.assertTrue(verify(q,'T_4 = 5')[0]); self.assertFalse(verify(q,'T_5 = 5')[0])
    def test_unsupported(self):
        with self.assertRaises(Unsupported): verify('Draw a graph','yes')
        with self.assertRaises(Unsupported): relation('x > __import__("os")')
