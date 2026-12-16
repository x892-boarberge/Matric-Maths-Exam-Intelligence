import unittest
from fractions import Fraction as F
from tutor.mmve import *
from tutor.mmve_text import verify

class CoreTests(unittest.TestCase):
    def test_ap(self):
        self.assertEqual(affine_start_indices(4,-1,117,26675),{21})
        self.assertEqual(affine_start_indices(3,1,117,20805),{4})
        self.assertEqual(affine_start_indices(3,1,117,20806),set())
    def test_gp(self):
        self.assertEqual(gp_term(4,F(-1,2),25),F(1,2)**22)
        self.assertEqual(gp_infinite(4,F(-1,2)),F(8,3))
        with self.assertRaises(ValueError): gp_infinite(4,1)
    def test_pattern(self):
        self.assertEqual(quadratic_pattern(10,19,26),(-1,12,-1))
        self.assertEqual(quadratic_vertex(-1,12,-1),(6,35))
    def test_wrong_answer(self):
        self.assertFalse(verify('Given sum_(p=k)^117 (3p + 1) = 20805, calculate k.','k = 5')[0])
    def test_unknown(self):
        with self.assertRaises(ValueError): verify('Unknown question','42')
    def test_invalid_index(self):
        with self.assertRaises(ValueError): ap_term(1,2,0)
    def test_other_kernels(self):
        self.assertEqual(squared_distance((0,0),(3,4)),25)
        self.assertEqual(mean([1,2,3]),2)
        self.assertEqual(compound_amount(100,F(1,10),2),121)
        self.assertEqual(polynomial_derivative([1,2,3]),(2,6))
        self.assertEqual(combinations(5,2),10)
if __name__=='__main__': unittest.main()
