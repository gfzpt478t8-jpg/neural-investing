import unittest
from dcf import implied_growth, implied_margin, value


class DCFTests(unittest.TestCase):
    def test_explicit_cash_flows(self):
        # Year-one NOPAT 16.5 minus 5 invested. Year two 16.83 minus 1.1.
        self.assertAlmostEqual(value(100, .1, .2), (11.5 + 15.73 / .07) / 1.09)
        self.assertAlmostEqual(value(100, -.1, -.2), (-18 - 19.26 / .07) / 1.09)

    def test_roundtrip(self):
        for w in (.07, .09, .11):
            for m in (-.5, -.11, 0., .2, .9):
                for g in (-.8, -.2, 0., .1, 1.):
                    ev = value(57, g, m, w)
                    self.assertAlmostEqual(implied_margin(57, ev, g, w), m)
                    self.assertAlmostEqual(implied_growth(57, ev, m, w), g)

    def test_flat_or_folded_growth(self):
        for m in (.01 / (1.09 * .75), .045 / (1.09 * .75)):
            self.assertIsNone(implied_growth(10, value(10, 0, m), m))
        m = .0275 / (1.09 * .75)
        self.assertAlmostEqual(value(10, -.25, m), value(10, .25, m))
        self.assertIsNone(implied_growth(10, value(10, .25, m), m))
        self.assertEqual(implied_growth(10, value(10, 0, m), m), 0)
        self.assertAlmostEqual(implied_growth(10, value(10, .95, m), m), .95)

    def test_infeasible_and_invalid(self):
        self.assertIsNone(implied_growth(100, value(100, 1.2, .2), .2))
        self.assertIsNone(implied_margin(100, value(100, .1, 1.), .1))
        self.assertIsNone(implied_margin(100, 0, -1))
        self.assertIsNone(implied_margin(100, float('nan'), .05))
        with self.assertRaises(ValueError):
            value(100, .1, .2, .02)


if __name__ == '__main__':
    unittest.main()
