"""Shared helpers for the regression models in this folder.

- Design matrices built by hand (treatment coding, explicit interactions, cell fixed effects),
  so every coefficient has a readable name and nothing is silently dropped for collinearity.
- OLS with cluster-robust (CR1) covariance, clustered by sampled table, t / F with G - 1 df.
- Firth-penalized logistic regression for grouped binomial counts (numpy), with penalized
  likelihood-ratio tests and profile penalized-likelihood confidence intervals. Firth keeps
  estimates finite when a cell is all-correct (separation), which ordinary logistic MLE cannot.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import linalg, optimize, stats

ROOT = Path(__file__).resolve().parents[2]
FORMATS = ('csv', 'json', 'xml', 'txt')
OTHERS = ('json', 'xml', 'txt')
ALPHA = 0.05


# ---------------------------------------------------------------- design matrices
def dummies(values, levels, prefix):
    """Indicator columns for every level in `levels` (the caller leaves out the reference)."""
    values = pd.Series(values).astype(str).to_numpy()
    return pd.DataFrame({f'{prefix}{lvl}': (values == str(lvl)).astype(float) for lvl in levels})


def fixed_effects(values, prefix='fe_'):
    """Indicators for all levels but the first (sorted); the model's intercept absorbs the first."""
    levels = sorted(pd.Series(values).astype(str).unique())
    return dummies(values, levels[1:], prefix)


def interact(a, b):
    """All pairwise products of the columns of two indicator frames, named `a:b`."""
    return pd.DataFrame({f'{ca}:{cb}': a[ca].to_numpy() * b[cb].to_numpy() for ca in a for cb in b})


def assemble(*frames, intercept=True):
    X = pd.concat([f.reset_index(drop=True) for f in frames], axis=1)
    if intercept:
        X.insert(0, 'const', 1.0)
    rank = np.linalg.matrix_rank(X.to_numpy())
    if rank < X.shape[1]:
        raise ValueError(f'design is rank deficient ({rank} < {X.shape[1]} columns)')
    return X


# ---------------------------------------------------------------- OLS, cluster-robust
def ols_cluster(y, X, groups):
    """OLS with CR1 cluster-robust covariance; t and F use G - 1 denominator df."""
    return sm.OLS(np.asarray(y, float), X).fit(
        cov_type='cluster', cov_kwds={'groups': pd.factorize(pd.Series(groups))[0]}, use_t=True)


def contrast(fit, weights):
    """Linear combination sum(w * beta) with its cluster-robust SE, t-based 95% CI and p."""
    names = list(fit.params.index)
    w = np.zeros(len(names))
    for k, v in weights.items():
        w[names.index(k)] = v
    est = float(w @ fit.params.to_numpy())
    se = float(math.sqrt(w @ fit.cov_params().to_numpy() @ w))
    df = float(fit.df_resid_inference) if getattr(fit, 'df_resid_inference', None) else float(fit.df_resid)
    q = stats.t.ppf(1 - ALPHA / 2, df)
    p = float(2 * stats.t.sf(abs(est / se), df)) if se > 0 else float('nan')
    return dict(estimate=est, se=se, ci95=[est - q * se, est + q * se], p_value=p, df=df)


def joint_test(fit, rows):
    """Wald F test that every linear combination in `rows` (list of weight dicts) is 0."""
    names = list(fit.params.index)
    R = np.zeros((len(rows), len(names)))
    for i, weights in enumerate(rows):
        for k, v in weights.items():
            R[i, names.index(k)] = v
    res = fit.f_test(R)
    return dict(F=float(np.squeeze(res.fvalue)), df_num=int(res.df_num), df_den=float(res.df_denom),
                p_value=float(res.pvalue), reject_H0=bool(res.pvalue < ALPHA))


def pct(log_effect):
    """Percent change implied by a difference on the log scale."""
    return 100 * (math.exp(log_effect) - 1)


def pct_row(c):
    """A log-scale contrast as percent change with a percent CI."""
    return dict(pct=pct(c['estimate']), ci95_pct=[pct(c['ci95'][0]), pct(c['ci95'][1])],
                log_estimate=c['estimate'], se=c['se'], p_value=c['p_value'])


# ---------------------------------------------------------------- Firth logistic, grouped binomial
def _expit(eta):
    return 1 / (1 + np.exp(-np.clip(eta, -35, 35)))


def firth_penalized_loglik(beta, y, n, X, offset=0.0):
    p = np.clip(_expit(X @ beta + offset), 1e-15, 1 - 1e-15)
    w = n * p * (1 - p)
    _, logdet = np.linalg.slogdet(X.T @ (X * w[:, None]))
    return float(np.sum(y * np.log(p) + (n - y) * np.log1p(-p)) + 0.5 * logdet)


def firth_logit(y, n, X, N=None, b0=None, max_iter=300, tol=1e-10):
    """Firth (Jeffreys-prior) penalized logistic regression for y successes out of n trials.

    Maximizes l*(b) = loglik(b) + 1/2 log det(X'WX), W = n p (1 - p). Its gradient is Firth's modified
    score U*(b) = X'(y - n p + h (1/2 - p)), h the hat values of W^1/2 X (X'WX)^-1 X'W^1/2.
    Optionally under a linear restriction b = b0 + N theta (N: columns spanning the free directions).
    The penalty always uses the full X, as R's logistf does for its penalized LR tests and profile
    intervals; refitting a smaller design instead would change the penalty and break nesting.
    Newton steps on theta with step halving on l*. Returns beta, (X'WX)^-1 at beta, and l*(beta).
    """
    y, n, X = np.asarray(y, float), np.asarray(n, float), np.asarray(X, float)
    k = X.shape[1]
    N = np.eye(k) if N is None else np.asarray(N, float)
    b0 = np.zeros(k) if b0 is None else np.asarray(b0, float)
    theta = np.zeros(N.shape[1])
    beta = b0 + N @ theta
    ll = firth_penalized_loglik(beta, y, n, X, 0.0)
    for _ in range(max_iter):
        if N.shape[1] == 0:
            break
        p = _expit(X @ beta)
        w = n * p * (1 - p)
        info_inv = np.linalg.pinv(X.T @ (X * w[:, None]), hermitian=True)
        h = w * np.einsum('ij,jk,ik->i', X, info_inv, X)
        grad = N.T @ (X.T @ (y - n * p + h * (0.5 - p)))
        XN = X @ N
        step = np.linalg.pinv(XN.T @ (XN * w[:, None]), hermitian=True) @ grad
        t = 1.0
        while True:
            cand = theta + t * step
            ll_new = firth_penalized_loglik(b0 + N @ cand, y, n, X, 0.0)
            if ll_new >= ll - 1e-12 or t < 1e-8:
                break
            t /= 2
        theta, ll_old, ll = cand, ll, ll_new
        beta = b0 + N @ theta
        if np.max(np.abs(t * step)) < tol and abs(ll - ll_old) < tol:
            break
    p = _expit(X @ beta)
    w = n * p * (1 - p)
    return dict(beta=beta, cov=np.linalg.pinv(X.T @ (X * w[:, None]), hermitian=True), loglik=ll)


def firth_lr_test(y, n, X, C, fit=None):
    """Penalized likelihood-ratio test of H0: C b = 0 (rows of C are the restrictions).

    The restricted fit maximizes the same penalized likelihood (full-design penalty) subject to C b = 0,
    so restricted models nested in each other give nested statistics.
    """
    X, C = np.asarray(X, float), np.atleast_2d(np.asarray(C, float))
    fit = fit or firth_logit(y, n, X)
    restricted = firth_logit(y, n, X, N=linalg.null_space(C))
    stat = max(0.0, 2 * (fit['loglik'] - restricted['loglik']))
    df = int(np.linalg.matrix_rank(C))
    p = float(stats.chi2.sf(stat, df))
    return dict(chi2=stat, df=df, p_value=p, reject_H0=bool(p < ALPHA))


def firth_profile_ci(y, n, X, j, fit=None, level=0.95, max_reach=25.0):
    """Profile penalized-likelihood CI for coefficient j: fix b_j, maximize l* over the rest.

    The search for each bound stops `max_reach` log-odds units from the estimate; a bound not reached
    by then is reported as +/- infinity (an odds ratio beyond about e^25 is not meaningful here).
    """
    y, n, X = np.asarray(y, float), np.asarray(n, float), np.asarray(X, float)
    fit = fit or firth_logit(y, n, X)
    crit = stats.chi2.ppf(level, 1)
    N = np.delete(np.eye(X.shape[1]), j, axis=1)

    def gap(b):
        b0 = np.zeros(X.shape[1])
        b0[j] = b
        sub = firth_logit(y, n, X, N=N, b0=b0)
        return 2 * (fit['loglik'] - sub['loglik']) - crit

    b0, se = fit['beta'][j], math.sqrt(fit['cov'][j, j])
    bounds = []
    for sign in (-1, 1):
        step, edge, found = min(max(se, 0.1), max_reach), b0, False
        while True:
            edge = b0 + sign * step
            if gap(edge) > 0:
                found = True
                break
            if step >= max_reach:
                break
            step = min(step * 1.6, max_reach)
        if not found:
            bounds.append(float(sign * math.inf))
            continue
        bounds.append(float(optimize.brentq(gap, *sorted((b0, edge)), xtol=1e-8)))
    return bounds


def firth_effect(y, n, X, name, fit=None):
    """Coefficient `name` of a Firth fit as log-odds, odds ratio, Wald SE and profile CI."""
    cols = list(X.columns)
    j = cols.index(name)
    fit = fit or firth_logit(y, n, X.to_numpy())
    lo, hi = firth_profile_ci(y, n, X.to_numpy(), j, fit=fit)
    b, se = float(fit['beta'][j]), float(math.sqrt(fit['cov'][j, j]))
    return dict(log_odds=b, se_wald=se, odds_ratio=math.exp(b), profile_ci95_log_odds=[lo, hi],
                profile_ci95_odds_ratio=[math.exp(lo), math.exp(hi)])


# ---------------------------------------------------------------- output
def fmt_p(p):
    return '<0.0001' if p < 1e-4 else f'{p:.4f}'


def fmt_p_eq(p):
    """p-value with its relation sign, for use in running text: 'p < 0.0001' or 'p = 0.0123'."""
    return 'p < 0.0001' if p < 1e-4 else f'p = {p:.4f}'


def decision(reject):
    return '**Reject H0**' if reject else 'Fail to reject H0'


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=float) + '\n', encoding='utf-8')


def coef_table(fit):
    ci = fit.conf_int()
    return pd.DataFrame({'estimate': fit.params, 'se_cluster': fit.bse, 'ci95_low': ci[0], 'ci95_high': ci[1],
                         't': fit.tvalues, 'p_value': fit.pvalues})
