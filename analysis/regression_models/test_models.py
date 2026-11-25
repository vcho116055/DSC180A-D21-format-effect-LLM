"""Cross-checks: each regression reproduces numbers already established elsewhere in analysis/.

Run from the repository root:
    uv run --locked python -m unittest analysis.regression_models.test_models -v
"""
import math
import unittest

import numpy as np

from analysis.regression_models import (
    file_inline_regression as m3, input_length_regression as m2, round2_call_regression as m4,
    token_format_regression as m1)
from analysis.regression_models.common import FORMATS, OTHERS


class Model1Tests(unittest.TestCase):
    def test_format_effect_is_mean_within_cell_log_difference(self):
        # With a balanced design and cell fixed effects, the OLS format coefficient is the mean
        # within-cell log difference from CSV.
        d = m1.load()
        _, eff = m1.fit_main(d)
        wide = d.pivot_table(index='cell', columns='format', values='log_out')
        for f in OTHERS:
            self.assertAlmostEqual(eff[f]['log_estimate'], float((wide[f] - wide['csv']).mean()), places=10)


class Model2Tests(unittest.TestCase):
    def test_unadjusted_format_effect_equals_model1(self):
        d = m1.load()
        _, a = m1.fit_main(d)
        s = m2.size_models(d)
        for f in OTHERS:
            self.assertAlmostEqual(s['format'][f]['unadjusted']['pct'], a[f]['pct'], places=8)

    def test_input_ratios_match_published_overhead(self):
        s = m2.size_models(m1.load())
        # Published November ratios are 1.81-1.83 (json), 2.76-2.83 (xml), 1.93-1.97 (txt), as arithmetic means.
        self.assertTrue(1.7 < s['input_ratio_vs_csv']['json'] < 1.9)
        self.assertTrue(2.6 < s['input_ratio_vs_csv']['xml'] < 2.9)
        self.assertTrue(1.85 < s['input_ratio_vs_csv']['txt'] < 2.0)


class Model3Tests(unittest.TestCase):
    def test_lpm_effects_equal_published_per_format_differences(self):
        d = m3.load()
        for col in m3.SCORINGS.values():
            lpm = m3.lpm(d, col)
            t = m3.per_table(d, col)
            for f in FORMATS:
                self.assertAlmostEqual(lpm['per_format'][f]['estimate'], float(t[f].mean()), places=8)
            self.assertAlmostEqual(lpm['pooled']['estimate'], float(t[list(FORMATS)].to_numpy().mean()), places=8)
        # The pooled strict difference is the published -5.903 pp (results/november_replication/REPORT.md).
        self.assertAlmostEqual(m3.lpm(d, 'exact_correct')['pooled']['estimate'], -5.9028, places=3)

    def test_exact_test_matches_hand_count(self):
        # Strict: six large negative contrasts and one small positive one -> 4 of 128 assignments as extreme.
        r = m3.exact_tests(m3.load(), 'exact_correct')
        self.assertEqual((r['worse'], r['better']), (6, 1))
        self.assertAlmostEqual(r['p_value'], 4 / 128)

    def test_firth_nested_tests_are_ordered(self):
        f = m3.firth(m3.load(), 'exact_correct')['tests']
        self.assertLessEqual(f['csv_vs_others_1df']['chi2'], f['homogeneity_3df']['chi2'] + 1e-8)
        self.assertLessEqual(f['homogeneity_3df']['chi2'], f['no_file_effect_4df']['chi2'] + 1e-8)


class Model4Tests(unittest.TestCase):
    def test_format_effect_matches_table_averaged_round2_direction(self):
        d = m4.load()
        _, eff = m4.fit_main(d)
        for f in OTHERS:
            self.assertLess(eff[f]['pct'], 0)
        # Balanced design: the fixed-effects and mixed-model format estimates coincide.
        mixed, _ = m4.fit_mixed(d)
        for f in OTHERS:
            self.assertTrue(math.isclose(mixed[f]['log_estimate'], eff[f]['log_estimate'], abs_tol=1e-6))

    def test_mean_tokens_match_round2_summary(self):
        means = m4.load().groupby('format').output_tokens.mean()
        np.testing.assert_allclose(means[['csv', 'json', 'xml', 'txt']], [69.0, 58.6, 54.9, 60.5], atol=0.05)


if __name__ == '__main__':
    unittest.main()
