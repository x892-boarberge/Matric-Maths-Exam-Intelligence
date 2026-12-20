import unittest
from pathlib import Path
from audit_presentation import inventory
import os

class InventoryTests(unittest.TestCase):
    def test_catalogue_preserved(self):
        result = inventory(Path(os.environ["METHODMARKER_ROOT"]))
        self.assertEqual(result["count"], 210)
        self.assertEqual(result["unique"], 210)
        self.assertEqual(len(result["wired"]) + len(result["missing"]), 210)

if __name__ == "__main__":
    unittest.main()
