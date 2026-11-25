"""Model 2. Is CSV's extra output explained by its shorter input?

CSV prompts are the shortest (JSON ~1.8x, TXT ~1.9x, XML ~2.8x), and CSV gives the most output tokens.
This model asks whether input length, rather than format itself, could account for that.

Data: the same 432 per-table means as Model 1 (../november_exports/output_tokens_by_table_task_format.csv).
Outcome log(mean output tokens); predictor log(mean input tokens), so its slope is an elasticity
(% change in output per 1% change in input). Cluster-robust SEs by table (36), t/F with 35 df.

  W  within table x task: log y = cell + log x  [+ format]
     Within a cell, input length differs only because format differs, so log x and format are nearly
     collinear. Reported with the collinearity diagnostic; not used to separate the two.
  S  across table sizes: log y = format x task + dataset + log x
     Within the same format and task, input length varies with table size (80 vs 400 rows). The slope is
     the size elasticity. Format coefficients in this model are length-adjusted: the CSV gap that remains
     after allowing output to scale with input as it does across table sizes.
     Variant S2 lets the slope differ by format (H0: one common slope).

Usage (from the repository root):
    uv run --locked python -m analysis.regression_models.input_length_regression
"""
import numpy as np
import pandas as pd

from analysis.regression_models.common import (
    ALPHA, OTHERS, ROOT, assemble, contrast, decision, dummies, fixed_effects, fmt_p, fmt_p_eq, interact,
    joint_test, ols_cluster, pct, pct_row, write_json)
from analysis.regression_models.token_format_regression import fit_main, load

OUT = ROOT / 'analysis/regression_models/results/input_length_regression'
TASKS = ('direct', 'attribute', 'join')


def within_models(d):
    F = dummies(d.format, OTHERS, '')
    cells = fixed_effects(d.cell)
    X_len = assemble(d[['log_in']], cells)
    only_len = ols_cluster(d.log_out, X_len, d.block)
    X_both = assemble(F, d[['log_in']], cells)
    both = ols_cluster(d.log_out, X_both, d.block)
    # How much of log input is explained by format + cell? (R^2 -> variance inflation for the slope.)
    aux = ols_cluster(d.log_in, assemble(F, cells), d.block)
    r2 = float(aux.rsquared)
    return dict(
        length_only=dict(elasticity=contrast(only_len, {'log_in': 1})),
        format_and_length=dict(elasticity=contrast(both, {'log_in': 1}),
                               format={f: pct_row(contrast(both, {f: 1})) for f in OTHERS}),
        collinearity=dict(r2_log_input_on_format_and_cell=r2, variance_inflation=1 / (1 - r2),
                          residual_sd_log_input=float(np.sqrt(aux.mse_resid))))


def ft_cells(d):
    """Format x task indicators (all 12; the intercept is dropped instead)."""
    ft = d.format + ':' + d.task
    return dummies(ft, sorted(ft.unique()), 'ft=')


def size_models(d):
    ds = dummies(d.dataset, ('redwine', 'titanic'), 'dataset=')
    unadj = ols_cluster(d.log_out, assemble(ft_cells(d), ds, intercept=False), d.block)
    X = assemble(ft_cells(d), ds, d[['log_in']], intercept=False)
    adj = ols_cluster(d.log_out, X, d.block)

    def format_vs_csv(fit, f):
        # Equal-weight average over the three tasks of (format - csv) within task.
        return contrast(fit, {**{f'ft={f}:{t}': 1 / 3 for t in TASKS}, **{f'ft=csv:{t}': -1 / 3 for t in TASKS}})

    # Mean within-cell difference in log input, format minus CSV (fixed by serialization).
    wide = d.pivot_table(index='cell', columns='format', values='log_in')
    delta = {f: float((wide[f] - wide['csv']).mean()) for f in OTHERS}
    beta = contrast(adj, {'log_in': 1})
    out = dict(elasticity=beta, delta_log_input=delta,
               input_ratio_vs_csv={f: float(np.exp(v)) for f, v in delta.items()},
               format={})
    for f in OTHERS:
        out['format'][f] = dict(unadjusted=pct_row(format_vs_csv(unadj, f)),
                                length_adjusted=pct_row(format_vs_csv(adj, f)),
                                length_implied_pct=pct(beta['estimate'] * delta[f]))
    # S2: format-specific slopes, centred within format x task so the format terms keep their meaning.
    centred = d.log_in - d.groupby(['format', 'task']).log_in.transform('mean')
    slopes = interact(dummies(d.format, ('csv', *OTHERS), ''), pd.DataFrame({'log_in_c': centred}))
    s2 = ols_cluster(d.log_out, assemble(ft_cells(d), ds, slopes, intercept=False), d.block)
    names = [f'{f}:log_in_c' for f in ('csv', *OTHERS)]
    out['slope_by_format'] = {f: contrast(s2, {f'{f}:log_in_c': 1}) for f in ('csv', *OTHERS)}
    out['slope_homogeneity'] = joint_test(s2, [{n: 1, names[0]: -1} for n in names[1:]])
    out['n_rows_share_of_length_variation'] = float(
        ols_cluster(centred, assemble(dummies(d.n_rows, ('400',), 'n_rows=')), d.block).rsquared)
    return out


def ci(r, key='ci95'):
    return f'[{r[key][0]:.3f}, {r[key][1]:.3f}]'


def pct_cells(r):
    return f"{r['pct']:+.1f}% [{r['ci95_pct'][0]:+.1f}, {r['ci95_pct'][1]:+.1f}]"


def readme(w, s, model_a):
    e = s['elasticity']
    c = w['collinearity']
    L = ['# Model 2: does input length explain the CSV output-token gap?', '',
         'CSV prompts are the shortest and CSV produces the most output tokens ([Model 1](../token_format_regression/README.md)). '
         'Could input length, not format, be the cause? Input length is fixed by the serialization, so the two '
         'cannot be fully separated. This model uses the variation that exists, and says what it can and cannot show.', '',
         '## Data', '',
         '- The same 432 per-table means as Model 1 (36 November tables x 3 tasks x 4 formats), from '
         '`analysis/november_exports/output_tokens_by_table_task_format.csv`, which also has mean input tokens.',
         '- Mean input length relative to CSV, same table and task: ' +
         ', '.join(f"{f} {s['input_ratio_vs_csv'][f]:.2f}x" for f in OTHERS) + '.', '',
         '## Model', '',
         '- **Outcome** log(mean output tokens); **predictor** log(mean input tokens). The slope is an elasticity: '
         'the percent change in output for a 1% longer input.',
         '- **Standard errors** cluster-robust by table (36 clusters), t and F with 35 df; alpha = 0.05, two-sided.',
         '- **W (within table and task):** fixed effects for each of the 108 table x task cells. Inside a cell, '
         'input length changes only because the format changes, so length and format carry almost the same '
         'information.',
         '- **S (across table sizes):** fixed effects for format x task (12) and dataset. Within one format and task, '
         'input length varies because tables have 80 or 400 rows. The slope says how output scales with input '
         'when the format is held fixed, and the format terms become **length-adjusted** format effects.', '',
         '## W. Within the same table and task', '',
         '| Model | Elasticity | 95% CI | p-value |', '| --- | --- | --- | --- |',
         f"| length only | {w['length_only']['elasticity']['estimate']:.3f} | {ci(w['length_only']['elasticity'])} | "
         f"{fmt_p(w['length_only']['elasticity']['p_value'])} |",
         f"| length + format | {w['format_and_length']['elasticity']['estimate']:.3f} | "
         f"{ci(w['format_and_length']['elasticity'])} | {fmt_p(w['format_and_length']['elasticity']['p_value'])} |",
         '', f"Format and cell explain **R^2 = {c['r2_log_input_on_format_and_cell']:.4f}** of log input length "
         f"(variance inflation {c['variance_inflation']:,.0f}; leftover SD {c['residual_sd_log_input']:.4f} on the "
         'log scale). Within a table, length is almost a relabelling of format, so this model cannot say which of '
         'the two matters. The "length + format" slope is estimated only from that leftover, i.e. from small '
         'table-to-table differences in how much longer each format is, so its sign and size should not be '
         'interpreted despite its p-value. ']
    lo = w['length_only']['elasticity']['estimate']
    L[-1] += (f"The length-only slope is **{'negative' if lo < 0 else 'positive'}** ({lo:.3f}): within a table, "
              f"the longer prompts are the ones with fewer output tokens. {'That is the format effect seen through length (CSV is shortest and longest-answering), not evidence that length lowers output.' if lo < 0 else ''}")
    L += ['', '## S. Across table sizes, format held fixed', '',
          f"**Size elasticity: {e['estimate']:.3f}** (95% CI {ci(e)}, {fmt_p_eq(e['p_value'])}). Within the same "
          f"format and task, output grows by about {e['estimate']:.2f}% for each 1% longer input. "
          f"Table size (80 vs 400 rows) accounts for {100 * s['n_rows_share_of_length_variation']:.1f}% of this "
          'within-format length variation.', '',
          'If output followed input length at this rate, a longer prompt would give more output, so CSV, the '
          'shortest, should produce the **fewest** tokens. The table compares the observed gap with that prediction.', '',
          '| Format | Input vs CSV | Observed change vs CSV | Predicted from length alone | Length-adjusted change vs CSV | Adjusted p |',
          '| --- | --- | --- | --- | --- | --- |']
    for f in OTHERS:
        r = s['format'][f]
        L.append(f"| {f} | {s['input_ratio_vs_csv'][f]:.2f}x | {pct_cells(r['unadjusted'])} | "
                 f"{r['length_implied_pct']:+.1f}% | {pct_cells(r['length_adjusted'])} | "
                 f"{fmt_p(r['length_adjusted']['p_value'])} |")
    h = s['slope_homogeneity']
    L += ['', '"Observed" is the format effect without the length term (point estimates equal Model 1A: '
          + ', '.join(f"{f} {model_a[f]['pct']:+.1f}%" for f in OTHERS) + '). "Predicted from length alone" is '
          'elasticity x log input ratio. "Length-adjusted" is the format effect with the length term in the model.', '',
          '### S2. Is the slope the same for every format?', '',
          f"H0: one common slope. F({h['df_num']}, {h['df_den']:.0f}) = {h['F']:.2f}, {fmt_p_eq(h['p_value'])}: "
          f"{decision(h['reject_H0'])}.", '',
          '| Format | Size elasticity | 95% CI |', '| --- | --- | --- |']
    for f, r in s['slope_by_format'].items():
        L.append(f"| {f} | {r['estimate']:.3f} | {ci(r)} |")
    L += [''] + interpretation(w, s) + [
        '## Caveats', '',
        '- **The size elasticity is not a pure prompt-length effect.** A 400-row table is longer and also has more '
        'records to scan, so the slope mixes "more text" with "harder search". It describes how output scales across '
        'the table sizes tested, not what would happen if a CSV prompt were padded to JSON length.',
        '- Only two table sizes, so the slope comes from essentially one contrast (80 vs 400 rows); linearity in '
        'log length is assumed, not checked.',
        '- A clean test needs input length varied with format held fixed (padding, or whitespace-only changes). '
        'That needs new API runs.',
        '- Exploratory and post-collection; 36 clusters; output tokens include reasoning tokens.', '',
        '## Files', '',
        '- Script: `analysis/regression_models/input_length_regression.py`. Run from the repository root: '
        '`uv run --locked python -m analysis.regression_models.input_length_regression`',
        '- `results.json`: every number above.', '']
    return '\n'.join(L)


def interpretation(w, s):
    e = s['elasticity']['estimate']
    adj = s['format']
    still = [f for f in OTHERS if adj[f]['length_adjusted']['p_value'] < ALPHA and adj[f]['length_adjusted']['pct'] < 0]
    L = ['## Interpretation', '']
    if e > 0:
        L.append(f'- **Input length does not explain the CSV gap; it points the other way.** Across table sizes, '
                 f'longer inputs bring more output (elasticity {e:.2f}). CSV is the shortest prompt, so length alone '
                 'predicts CSV should give the fewest output tokens, yet it gives the most.')
        L.append('- After adjusting for length, the gap vs CSV is **larger**, not smaller: ' + ', '.join(
            f"{f} {adj[f]['length_adjusted']['pct']:+.1f}%" for f in OTHERS) +
            f" ({len(still)}/3 significant). CSV's extra output looks like a property of the format, not of its length.")
    else:
        L.append(f'- Across table sizes the elasticity is {e:.2f}, so longer inputs do not bring more output here. '
                 'The length-adjusted effects are in table S.')
    L += ['- Within a single table, length and format cannot be separated (W), so this argument depends on the '
          'across-size slope carrying over to format-driven length differences. That is an assumption, not a result.', '']
    return L


def main():
    d = load()
    _, model_a = fit_main(d)
    w, s = within_models(d), size_models(d)
    write_json(OUT / 'results.json', dict(
        status='post-collection exploratory regression; no API calls',
        source='analysis/november_exports/output_tokens_by_table_task_format.csv', n_obs=len(d),
        clusters=int(d.block.nunique()), outcome='log(mean output tokens)', predictor='log(mean input tokens)',
        W_within_table_task=w, S_across_sizes=s))
    text = readme(w, s, model_a)
    (OUT / 'README.md').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
