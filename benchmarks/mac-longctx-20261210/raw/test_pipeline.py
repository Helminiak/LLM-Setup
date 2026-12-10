import unittest
from pkg import pipeline

class T(unittest.TestCase):
    def test_mid(self):
        self.assertEqual(423426, pipeline.run_to(1000, 21))
    def test_final(self):
        self.assertEqual(310653, pipeline.run(1000))

if __name__ == '__main__':
    unittest.main()
