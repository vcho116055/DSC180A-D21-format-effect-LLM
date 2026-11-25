"""Unit tests for the shared regression helpers.

Run from the repository root:
    uv run --locked python -m unittest analysis.regression_models.test_common -v
"""
import math
import unittest

import numpy as np
import pandas as pd
import statsmodels.api as sm

from analysis.regression_models import common


class FirthTests(unittest.TestCase):
    def test_intercept_only_matches_closed_form(self):
        # For an intercept-only binomial model Firth gives logit((y + 1/2) / (n + 1)), finite even when y = n.
        for y, n in ((216, 216), (167, 216), (0, 30)):
            fit = common.firth_logit([y], [n], np.ones((1, 1)))
            self.assertAlmostEqual(fit['beta'][0], math.log((y + 0.5) / (n - y + 0.5)), places=7)

    def test_saturated_two_by_two_is_haldane_corrected_odds_ratio(self):
        # Saturated 2x2 table: Firth equals adding 1/2 to every cell.
        y, n = np.array([215.0, 167.0]), np.array([216.0, 216.0])
        X = np.array([[1.0, 0.0], [1.0, 1.0]])
        fit = common.firth_logit(y, n, X)
        expected = math.log((167.5 / 49.5) / (215.5 / 1.5))
        self.assertAlmostEqual(fit['beta'][1], expected, places=7)

    def test_close_to_mle_without_separation(self):
        rng = np.random.default_rng(1)
        X = np.column_stack([np.ones(200), rng.normal(size=200), rng.normal(size=200)])
        n = np.full(200, 50.0)
        y = rng.binomial(50, 1 / (1 + np.exp(-(X @ np.array([0.2, 0.5, -0.3])))))
        mle = sm.GLM(np.column_stack([y, n - y]), X, family=sm.families.Binomial()).fit()
        fit = common.firth_logit(y, n, X)
        np.testing.assert_allclose(fit['beta'], mle.params, atol=0.01)

    def test_profile_ci_brackets_estimate_and_lr_is_nonnegative(self):
        y, n = np.array([215.0, 167.0, 216.0, 214.0]), np.full(4, 216.0)
        X = pd.DataFrame({'const': 1.0, 'b': [0.0, 1.0, 0.0, 1.0]})
        eff = common.firth_effect(y, n, X, 'b')
        lo, hi = eff['profile_ci95_log_odds']
        self.assertLess(lo, eff['log_odds'])
        self.assertGreater(hi, eff['log_odds'])
        lr = common.firth_lr_test(y, n, X.to_numpy(), [[0, 1]])
        self.assertGreaterEqual(lr['chi2'], 0)
        self.assertEqual(lr['df'], 1)

    def test_profile_ci_endpoints_are_where_lr_crosses_critical_value(self):
        y, n = np.array([215.0, 167.0, 216.0, 214.0]), np.full(4, 216.0)
        X = pd.DataFrame({'const': 1.0, 'b': [0.0, 1.0, 0.0, 1.0]})
        fit = common.firth_logit(y, n, X.to_numpy())
        for edge in common.firth_effect(y, n, X, 'b', fit=fit)['profile_ci95_log_odds']:
            b0 = np.array([0.0, edge])
            sub = common.firth_logit(y, n, X.to_numpy(), N=[[1.0], [0.0]], b0=b0)
            self.assertAlmostEqual(2 * (fit['loglik'] - sub['loglik']), 3.841459, places=4)

    def test_nested_restrictions_give_nested_statistics(self):
        # One restriction implied by three: its penalized LR statistic can be no larger.
        rng = np.random.default_rng(3)
        g = np.repeat(np.arange(4), 6)
        X = np.column_stack([np.ones(24), *(1.0 * (g == k) for k in (1, 2, 3)), rng.normal(size=24)])
        n = np.full(24, 20.0)
        y = rng.binomial(20, 1 / (1 + np.exp(-(1 + 0.8 * (g == 1) - 0.5 * (g == 3)))))
        y[g == 2] = 20  # an all-correct group, as in the file-vs-inline data
        three = common.firth_lr_test(y, n, X, np.eye(5)[1:4])
        one = common.firth_lr_test(y, n, X, [[0, 1, -0.5, -0.5, 0]])
        self.assertEqual(three['df'], 3)
        self.assertLessEqual(one['chi2'], three['chi2'] + 1e-8)


class DesignTests(unittest.TestCase):
    def test_rank_deficient_design_is_rejected(self):
        a = common.dummies(['x', 'y', 'x'], ['x', 'y'], 'g_')
        with self.assertRaises(ValueError):
            common.assemble(a)  # both levels plus an intercept

    def test_cluster_contrast_matches_coefficient(self):
        rng = np.random.default_rng(2)
        X = pd.DataFrame({'const': 1.0, 'x': rng.normal(size=60)})
        y = 1 + 2 * X.x + rng.normal(size=60)
        fit = common.ols_cluster(y, X, np.repeat(np.arange(12), 5))
        c = common.contrast(fit, {'x': 1})
        self.assertAlmostEqual(c['estimate'], fit.params['x'])
        self.assertAlmostEqual(c['se'], fit.bse['x'])
        self.assertAlmostEqual(c['p_value'], fit.pvalues['x'], places=10)
        self.assertEqual(c['df'], 11)


if __name__ == '__main__':
    unittest.main()
