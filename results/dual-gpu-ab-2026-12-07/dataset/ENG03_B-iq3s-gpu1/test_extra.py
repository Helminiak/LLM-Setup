"""Extra tests (separate from the provided spec file). Run:
   python3 -m unittest test_extra
"""
import unittest

from interval_set import merge_ranges, total_covered


class TestExtras(unittest.TestCase):
    def test_input_not_mutated(self):
        src = [(5, 7), (1, 2), (2, 3)]
        snapshot = list(src)
        merge_ranges(src)
        self.assertEqual(src, snapshot)

    def test_touching_with_contained(self):
        # [1,5) touches/contains [3,4); must stay one range
        self.assertEqual(merge_ranges([(1, 5), (3, 4)]), [(1, 5)])

    def test_negative_touching(self):
        self.assertEqual(merge_ranges([(-3, -1), (-1, 0)]), [(-3, 0)])

    def test_adjacent_then_gap(self):
        # [1,2)+[2,3) merge, then gap before [5,6)
        self.assertEqual(merge_ranges([(1, 2), (2, 3), (5, 6)]), [(1, 3), (5, 6)])

    def test_all_empty(self):
        self.assertEqual(merge_ranges([(2, 2), (5, 4), (0, 0)]), [])

    def test_single(self):
        self.assertEqual(merge_ranges([(3, 9)]), [(3, 9)])

    def test_total_covered_touching_chain(self):
        # [1,2)+[2,3)+[3,4) == 3 points
        self.assertEqual(total_covered([(1, 2), (2, 3), (3, 4)]), 3)

    def test_total_covered_empty(self):
        self.assertEqual(total_covered([(5, 5), (7, 6)]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)