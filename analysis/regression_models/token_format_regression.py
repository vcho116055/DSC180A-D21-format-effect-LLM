"""Model 1. November output tokens: format effect, and whether it changes with task, table size or dataset.

Data: ../november_exports/output_tokens_by_table_task_format.csv (36 tables x 3 tasks x 4 formats = 432
per-table means; each mean covers 12 calls, one cell 11). Post-collection, exploratory; no API calls.

Outcome: log(mean output tokens), so a coefficient b reads as a 100 * (exp(b) - 1) percent change vs CSV.
Every model has table x task fixed effects (108 cells): format effects are estimated only from comparisons
within the same table and task, so dataset, size, task and table difficulty cannot bias them.
Standard errors are cluster-robust by table (36 clusters), t and F with 35 denominator df.

  A  main effect:      log y = cell + format
  B  one moderator:    log y = cell + format x G, G in {task, size, dataset}; H0: format effect equal across G
  C  all moderators:   log y = cell + format + format:task + format:size + format:dataset (each family adjusted)
  D  check:            linear mixed model, random intercept per table and per table x task

Usage (from the repository root):
    uv run --locked python -m analysis.regression_models.token_format_regression
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from analysis.regression_models.common import (
    ALPHA, OTHERS, ROOT, assemble, coef_table, contrast, decision, dummies, fixed_effects, fmt_p, fmt_p_eq, interact,
    joint_test, ols_cluster, pct, pct_row, write_json)

SOURCE = ROOT / 'analysis/november_exports/output_tokens_by_table_task_format.csv'
OUT = ROOT / 'analysis/regression_models/results/token_format_regression'
MODERATORS = {'task': ('direct', 'attribute', 'join'), 'n_rows': ('80', '400'),
              'dataset': ('medical', 'redwine', 'titanic')}


def load():
    d = pd.read_csv(SOURCE)
    assert len(d) == 432 and d.block.nunique() == 36 and (d.groupby(['block', 'task']).format.nunique() == 4).all()
    d['n_rows'] = d.n_rows.astype(str)
    d['log_out'] = np.log(d.mean_output_tokens)
    d['log_in'] = np.log(d.mean_input_tokens)
    d['cell'] = d.block + '|' + d.task
    return d.reset_index(drop=True)


def fmt_dummies(d):
    return dummies(d.format, OTHERS, '')


def fit_main(d):
    X = assemble(fmt_dummies(d), fixed_effects(d.cell))
    fit = ols_cluster(d.log_out, X, d.block)
    return fit, {f: pct_row(contrast(fit, {f: 1})) for f in OTHERS}


def fit_by(d, g):
    levels = MODERATORS[g]
    X = assemble(interact(fmt_dummies(d), dummies(d[g], levels, f'{g}=')), fixed_effects(d.cell))
    fit = ols_cluster(d.log_out, X, d.block)
    effects = {lvl: {f: pct_row(contrast(fit, {f'{f}:{g}={lvl}': 1})) for f in OTHERS} for lvl in levels}
    rows = [{f'{f}:{g}={lvl}': 1, f'{f}:{g}={levels[0]}': -1} for f in OTHERS for lvl in levels[1:]]
    return dict(effects=effects, homogeneity=joint_test(fit, rows))


def fit_all(d):
    F = fmt_dummies(d)
    families = {g: interact(F, dummies(d[g], MODERATORS[g][1:], f'{g}=')) for g in MODERATORS}
    X = assemble(F, *families.values(), fixed_effects(d.cell))
    fit = ols_cluster(d.log_out, X, d.block)
    tests = {g: joint_test(fit, [{c: 1} for c in cols.columns]) for g, cols in families.items()}
    return fit, tests


def fit_mixed(d):
    data = d.assign(json=(d.format == 'json') * 1.0, xml=(d.format == 'xml') * 1.0, txt=(d.format == 'txt') * 1.0)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        m = smf.mixedlm('log_out ~ json + xml + txt + C(task) + C(n_rows) + C(dataset)', data, groups='block', re_formula='1',
                        vc_formula={'cell': '0 + C(task)'}).fit(reml=True)
    return {f: dict(pct=pct(m.params[f]), log_estimate=float(m.params[f]), se=float(m.bse[f]),
                    p_value=float(m.pvalues[f])) for f in OTHERS}, dict(
        table_variance=float(m.cov_re.iloc[0, 0]), table_task_variance=float(m.vcomp[0]),
        residual_variance=float(m.scale), converged=bool(m.converged))


def effect_cells(r):
    lo, hi = r['ci95_pct']
    return f"{r['pct']:+.1f}% | [{lo:+.1f}, {hi:+.1f}] | {fmt_p(r['p_value'])}"


def readme(d, main, by, all_tests, mixed, mixed_var, means):
    m = main
    L = ['# Model 1: output tokens by format, with task, size and dataset moderators', '',
         'Regression version of the November output-token test in '
         '[`../../../november_token_tests/`](../../../november_token_tests/SUMMARY.md). That test showed '
         'CSV gives the most output tokens; this model estimates **how large the gap is in percent**, and '
         '**whether it changes with task, table size or dataset**.', '',
         '## Data', '',
         '- November primary stage, 36 sampled tables (Titanic, red wine, medical x 80/400 rows x 6) x 3 tasks '
         '(direct, attribute, join) x 4 formats = **432 per-table means** from '
         '`analysis/november_exports/output_tokens_by_table_task_format.csv`. Each mean covers 12 calls '
         '(original/altered x named/neutral x 3 repeats); one cell has 11 after an API error.',
         '- Output tokens include hidden reasoning tokens.', '',
         'Observed mean output tokens (average of per-table means):', '',
         '| Task | csv | json | xml | txt |', '| --- | --- | --- | --- | --- |']
    for task, row in means.iterrows():
        L.append(f'| {task} | ' + ' | '.join(f'{row[f]:.1f}' for f in ('csv', 'json', 'xml', 'txt')) + ' |')
    L += ['', '## Model', '',
          '- **Outcome:** log(mean output tokens). A coefficient b means output tokens are 100 x (exp(b) - 1) '
          'percent higher than CSV.',
          '- **Fixed effects for every table x task cell (108).** Format effects come only from comparing formats '
          'on the same table and task, so dataset, size, task and table difficulty cannot bias them.',
          '- **Standard errors:** cluster-robust by table (36 clusters); t and F tests use 35 denominator df. '
          'This allows any correlation among the 12 values from the same table.',
          f'- **alpha = {ALPHA}**, two-sided. Moderator tests are Wald F tests of the interaction terms.',
          '- **Check:** a linear mixed model with random intercepts for table and for table x task (REML), '
          'with task, size and dataset as fixed main effects.', '',
          '## A. Average format effect (vs CSV)', '',
          'H0: the format coefficient is 0 (same output tokens as CSV).', '',
          '| Format | Change vs CSV | 95% CI | p-value |', '| --- | --- | --- | --- |']
    for f in OTHERS:
        L.append(f'| {f} | {effect_cells(m[f])} |')
    L += ['', '## B. Does the CSV gap depend on task, size or dataset?', '',
          'One moderator at a time. The format effect is estimated separately in each level; H0 (homogeneity): '
          'the three format effects are the same in every level.', '']
    names = {'task': 'Task', 'n_rows': 'Table size (rows)', 'dataset': 'Dataset'}
    for g, res in by.items():
        h = res['homogeneity']
        L += [f"**{names[g]}** - homogeneity F({h['df_num']}, {h['df_den']:.0f}) = {h['F']:.2f}, "
              f"{fmt_p_eq(h['p_value'])}: {decision(h['reject_H0'])}", '',
              '| Level | json vs csv | xml vs csv | txt vs csv |', '| --- | --- | --- | --- |']
        for lvl, eff in res['effects'].items():
            cells = []
            for f in OTHERS:
                r = eff[f]
                cells.append(f"{r['pct']:+.1f}% [{r['ci95_pct'][0]:+.1f}, {r['ci95_pct'][1]:+.1f}]")
            L.append(f'| {lvl} | ' + ' | '.join(cells) + ' |')
        L.append('')
    L += ['## C. All moderators together', '',
          'Format x task, format x size and format x dataset in one model, each family tested adjusting for '
          'the others. H0: that family of interactions is 0.', '',
          '| Interaction family | F | df | p-value | Decision |', '| --- | --- | --- | --- | --- |']
    for g, t in all_tests.items():
        L.append(f"| format x {names[g].lower()} | {t['F']:.2f} | ({t['df_num']}, {t['df_den']:.0f}) | "
                 f"{fmt_p(t['p_value'])} | {decision(t['reject_H0'])} |")
    L += ['', '## D. Mixed-model check', '',
          '| Format | Change vs CSV (fixed-effects model) | Change vs CSV (mixed model) | Mixed-model p |',
          '| --- | --- | --- | --- |']
    for f in OTHERS:
        L.append(f"| {f} | {m[f]['pct']:+.1f}% | {mixed[f]['pct']:+.1f}% | {fmt_p(mixed[f]['p_value'])} |")
    L += ['', f"Variance components (log scale): table {mixed_var['table_variance']:.4f}, table x task "
          f"{mixed_var['table_task_variance']:.4f}, residual {mixed_var['residual_variance']:.4f}. Converged: "
          f"{mixed_var['converged']}. The design is balanced, so the two models should agree closely on format.", '']
    L += interpretation(m, by, all_tests)
    L += ['## Caveats', '',
          '- Exploratory, post-collection; the direction of the CSV effect was known from Round 2 and the '
          'November permutation tests before this model was fit.',
          '- Format and input length are confounded (CSV prompts are the shortest); Model 2 '
          '([`../input_length_regression/`](../input_length_regression/README.md)) looks at that.',
          '- Only 36 clusters: cluster-robust tests are approximate, and the 6-df moderator tests use a 35-df '
          'denominator. Moderator results are descriptive about these three sources.',
          '- The size moderation does not carry over to Round 2: there the CSV gap is smaller in the larger (200-row) '
          'tables, not larger ([Model 4](../round2_call_regression/README.md)). Treat it as specific to this study.',
          '- Per-table means average over cue, version and repeats; those factors are modeled for Round 2 in '
          '[`../round2_call_regression/`](../round2_call_regression/README.md).', '',
          '## Files', '',
          '- Script: `analysis/regression_models/token_format_regression.py`. Run from the repository root: '
          '`uv run --locked python -m analysis.regression_models.token_format_regression`',
          '- `results.json`: every number above. `coefficients_main.csv`: model A coefficients (cell fixed '
          'effects omitted).', '']
    return '\n'.join(L)


def interpretation(m, by, all_tests):
    sig = [f for f in OTHERS if m[f]['p_value'] < ALPHA]
    lo = min(-m[f]['pct'] for f in OTHERS)
    hi = max(-m[f]['pct'] for f in OTHERS)
    mods = [g for g, t in all_tests.items() if t['reject_H0']]
    one = [g for g, r in by.items() if r['homogeneity']['reject_H0']]
    names = {'task': 'task', 'n_rows': 'table size', 'dataset': 'dataset'}
    L = ['## Interpretation', '',
         f"- **CSV produces more output tokens than every other format.** Within the same table and task, "
         f"JSON, XML and TXT produce {lo:.0f}-{hi:.0f}% fewer output tokens than CSV "
         f"({len(sig)}/3 significant at {ALPHA})."]
    if one or mods:
        L.append('- **The size of the gap is not constant.** One moderator at a time, homogeneity is rejected for '
                 + (', '.join(names[g] for g in one) or 'none') + '; with all three in one model, for '
                 + (', '.join(names[g] for g in mods) or 'none') + '.')
    else:
        L.append('- **No detectable moderation:** the gap is not significantly different across tasks, sizes '
                 'or datasets.')
    for g, res in by.items():
        avg = {lvl: np.mean([-eff[f]['pct'] for f in OTHERS]) for lvl, eff in res['effects'].items()}
        big, small = max(avg, key=avg.get), min(avg, key=avg.get)
        label = (lambda v: f'{v}-row tables') if g == 'n_rows' else (lambda v: v)
        L.append(f'  - By {names[g]}: the average reduction vs CSV is largest for {label(big)} '
                 f'({avg[big]:.0f}%) and smallest for {label(small)} ({avg[small]:.0f}%).')
    L.append('- In every level of every moderator the point estimate is a reduction relative to CSV, '
             'so the direction is consistent even where its size varies.' if all(
                 by[g]['effects'][lvl][f]['pct'] < 0 for g in by for lvl in by[g]['effects'] for f in OTHERS)
             else '- In at least one level a format is not lower than CSV; see table B.')
    L.append('')
    return L


def main():
    d = load()
    fit, main_eff = fit_main(d)
    by = {g: fit_by(d, g) for g in MODERATORS}
    _, all_tests = fit_all(d)
    mixed, mixed_var = fit_mixed(d)
    means = d.pivot_table(index='task', columns='format', values='mean_output_tokens', aggfunc='mean')
    means.loc['all tasks'] = d.groupby('format').mean_output_tokens.mean()
    means = means.loc[['direct', 'attribute', 'join', 'all tasks']]
    OUT.mkdir(parents=True, exist_ok=True)
    ct = coef_table(fit)
    ct[~ct.index.str.startswith('fe_')].round(6).to_csv(OUT / 'coefficients_main.csv')
    write_json(OUT / 'results.json', dict(
        status='post-collection exploratory regression; no API calls', source=str(SOURCE.relative_to(ROOT)),
        outcome='log(mean output tokens per table, task, format)', n_obs=len(d), clusters=int(d.block.nunique()),
        fixed_effects='table x task (108 cells)', se='cluster-robust by table (CR1), t/F with G-1 df',
        A_main_effects=main_eff, B_one_moderator=by, C_all_moderators=all_tests,
        D_mixed_model=dict(effects=mixed, variance=mixed_var), observed_means=means.round(4).to_dict('index')))
    text = readme(d, main_eff, by, all_tests, mixed, mixed_var, means)
    (OUT / 'README.md').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
