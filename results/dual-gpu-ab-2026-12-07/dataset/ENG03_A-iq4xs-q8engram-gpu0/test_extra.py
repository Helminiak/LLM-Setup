"""Extra acceptance tests for the ENG03 fix. Kept separate from the provided
test_interval_set.py, which must not be modified."""
import unittest

from interval_set import merge_ranges, total_covered


class TestMergeRangesExtra(unittest.TestCase):
    def test_input_not_mutated(self):
        inp = [(3, 5), (1, 3), (5, 5), (7, 6)]
        snapshot = list(inp)
        out = merge_ranges(inp)
        self.assertEqual(inp, snapshot)
        self.assertEqual(out, [(1, 5)])

    def test_result_is_new_list_of_tuples(self):
        inp = [(1, 3), (3, 5)]
        out = merge_ranges(inp)
        self.assertIsNot(out, inp)
        self.assertTrue(all(isinstance(r, tuple) for r in out))

    def test_touch_plus_gap_mixed(self):
        # (1,3)+(3,5) touch and merge; (6,8) is separated by gap point 5.
        self.assertEqual(merge_ranges([(1, 3), (3, 5), (6, 8)]), [(1, 5), (6, 8)])

    def test_duplicate_ranges(self):
        self.assertEqual(merge_ranges([(2, 4), (2, 4)]), [(2, 4)])

    def test_negative_and_zero_ranges(self):
        self.assertEqual(merge_ranges([(-5, -3), (-3, 0), (0, 2)]), [(-5, 2)])

    def test_single_range_passthrough(self):
        self.assertEqual(merge_ranges([(4, 9)]), [(4, 9)])

    def test_output_sorted_and_disjoint(self):
        out = merge_ranges([(9, 12), (1, 3), (3, 4), (20, 25), (12, 14)])
        self.assertEqual(out, [(1, 4), (9, 14), (20, 25)])
        for (lo1, hi1), (lo2, hi2) in zip(out, out[1:]):
            self.assertLess(hi1, lo2)  # strictly disjoint AND non-touching

    def test_all_empty_dropped(self):
        self.assertEqual(merge_ranges([(3, 3), (2, 1), (0, 0)]), [])


class TestTotalCoveredExtra(unittest.TestCase):
    def test_touching_counts_no_gap(self):
        self.assertEqual(total_covered([(1, 3), (3, 5)]), 4)

    def test_overlap_no_double_count(self):
        self.assertEqual(total_covered([(0, 5), (3, 10)]), 10)

    def test_gap_not_counted(self):
        self.assertEqual(total_covered([(0, 2), (4, 6)]), 4)

    def test_empty_input_zero(self):
        self.assertEqual(total_covered([]), 0)

    def test_only_empty_ranges_zero(self):
        self.assertEqual(total_covered([(5, 5), (3, 1)]), 0)

    def test_input_not_mutated(self):
        inp = [(0, 5), (2, 7)]
        snapshot = list(inp)
        total_covered(inp)
        self.assertEqual(inp, snapshot)


if __name__ == "__main__":
    unittest.main(verbosity=2)