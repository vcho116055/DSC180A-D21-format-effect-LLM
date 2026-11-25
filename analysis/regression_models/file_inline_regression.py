"""Model 3. File upload vs inline: is the accuracy loss specific to CSV? (delivery x format interaction)

Data: ../november_exports/file_vs_inline_by_table_format.csv, November file stage and its matched inline
calls: 12 tables x 4 formats x 2 deliveries = 96 cells of 18 attempts (3 tasks x original/altered x 3 repeats).
Outcome: strictly correct attempts (API failures count as wrong, as in the published contrast), and the
post-collection precision-tolerant scoring (numeric differences <= 1e-12 accepted) as a sensitivity.

Two estimators, both with the effect of uploading estimated separately for each format:
  LPM    percent correct = table x format cell + file:format (4 terms). Cluster-robust by table
         (12 clusters, t/F with 11 df). Effects in percentage points; no separation problem.
  Firth  logit P(correct) = table + format + file:format, grouped binomial, Firth-penalized because inline
         TXT and XML are 216/216 correct (ordinary logistic MLE would diverge). Penalized likelihood-ratio
         tests and profile penalized-likelihood 95% CIs for odds ratios. Assumes independent attempts.
Hypotheses: H0a the file effect is the same for all four formats (3 df); H0b the CSV file effect equals the
average of the other three (1 df); H0c no file effect at all (pooled, 1 df).

Usage (from the repository root):
    uv run --locked python -m analysis.regression_models.file_inline_regression
"""
import numpy as np
import pandas as pd

from analysis.regression_models.common import (
    ALPHA, FORMATS, OTHERS, ROOT, assemble, contrast, decision, dummies, firth_effect, firth_logit, firth_lr_test,
    fixed_effects, fmt_p, fmt_p_eq, interact, joint_test, ols_cluster, write_json)
from analysis.round2_format_tests.stat_tests import sign_flip_test

SOURCE = ROOT / 'analysis/november_exports/file_vs_inline_by_table_format.csv'
OUT = ROOT / 'analysis/regression_models/results/file_inline_regression'
SCORINGS = {'strict': 'exact_correct', 'tolerant': 'tolerant_correct'}


def load():
    d = pd.read_csv(SOURCE)
    assert len(d) == 96 and d.block.nunique() == 12 and (d.attempts == 18).all()
    assert d.groupby('delivery').exact_correct.sum().to_dict() == {'file': 811, 'inline': 862}
    d['file'] = (d.delivery == 'file').astype(float)
    d['cell'] = d.block + '|' + d.format
    return d.reset_index(drop=True)


def file_by_format(d):
    return interact(pd.DataFrame({'file': d.file}), dummies(d.format, FORMATS, ''))


def lpm(d, col):
    y = 100 * d[col] / d.attempts
    fit = ols_cluster(y, assemble(file_by_format(d), fixed_effects(d.cell)), d.block)
    names = [f'file:{f}' for f in FORMATS]
    per = {f: contrast(fit, {f'file:{f}': 1}) for f in FORMATS}
    return dict(
        per_format=per,
        pooled=contrast(fit, {n: 1 / 4 for n in names}),
        csv_minus_others=contrast(fit, {'file:csv': 1, **{f'file:{f}': -1 / 3 for f in OTHERS}}),
        others_pooled=contrast(fit, {f'file:{f}': 1 / 3 for f in OTHERS}),
        homogeneity=joint_test(fit, [{n: 1, 'file:csv': -1} for n in names[1:]]),
        no_file_effect=joint_test(fit, [{n: 1} for n in names]))


def restriction(columns, rows):
    """Restriction matrix C (one row per weight dict) over the named design columns."""
    C = np.zeros((len(rows), len(columns)))
    for i, weights in enumerate(rows):
        for k, v in weights.items():
            C[i, columns.index(k)] = v
    return C


def firth(d, col):
    y, n = d[col].to_numpy(float), d.attempts.to_numpy(float)
    base = [fixed_effects(d.block, 'table='), dummies(d.format, OTHERS, 'format=')]
    X_full = assemble(*base, file_by_format(d))
    is_csv = (d.format == 'csv').astype(float)
    X_csv = assemble(*base, pd.DataFrame({'file:csv': d.file * is_csv, 'file:other': d.file * (1 - is_csv)}))
    X_one = assemble(*base, d[['file']])
    full = firth_logit(y, n, X_full.to_numpy())
    cols = list(X_full.columns)
    C = {'homogeneity_3df': [{f'file:{f}': 1, 'file:csv': -1} for f in OTHERS],
         'csv_vs_others_1df': [{'file:csv': 1, **{f'file:{f}': -1 / 3 for f in OTHERS}}],
         'no_file_effect_4df': [{f'file:{f}': 1} for f in FORMATS]}
    # Pearson dispersion of the full model: > 1 means attempts in a cell are more alike than independent.
    p = 1 / (1 + np.exp(-(X_full.to_numpy() @ full['beta'])))
    pearson = float(np.sum((y - n * p) ** 2 / (n * p * (1 - p))))
    return dict(
        per_format={f: firth_effect(y, n, X_full, f'file:{f}', fit=full) for f in FORMATS},
        csv_vs_other={k: firth_effect(y, n, X_csv, f'file:{k}') for k in ('csv', 'other')},
        pooled=firth_effect(y, n, X_one, 'file'),
        tests={k: firth_lr_test(y, n, X_full.to_numpy(), restriction(cols, rows), fit=full) for k, rows in C.items()},
        pearson_dispersion=pearson / (len(y) - X_full.shape[1]))


def per_table(d, col):
    """Per-table file-minus-inline differences (pp) for each format, and the CSV-minus-others contrast."""
    w = d.pivot_table(index=['block', 'format'], columns='delivery', values=col).reset_index()
    w['diff'] = 100 * (w.file - w.inline) / 18
    t = w.pivot(index='block', columns='format', values='diff')[list(FORMATS)]
    t['csv_minus_others'] = t.csv - t[list(OTHERS)].mean(axis=1)
    return t


def exact_tests(d, col):
    """Exact sign-flip test of the per-table CSV-minus-others contrast (the 1-df interaction, H0b)."""
    t = per_table(d, col)
    r = sign_flip_test(t.csv_minus_others.to_numpy())
    return dict(mean=float(t.csv_minus_others.mean()), worse=int((t.csv_minus_others < -1e-9).sum()),
                better=int((t.csv_minus_others > 1e-9).sum()), p_value=r['p_value'], method=r['method'],
                reject_H0=bool(r['p_value'] < ALPHA), per_table=t.round(4).to_dict('index'))


def pp(c):
    return f"{c['estimate']:+.2f} | [{c['ci95'][0]:+.2f}, {c['ci95'][1]:+.2f}] | {fmt_p(c['p_value'])}"


def odds(e):
    lo, hi = e['profile_ci95_odds_ratio']
    show = lambda v: '0 (unbounded)' if v == 0 else ('inf (unbounded)' if np.isinf(v) else f'{v:.3f}')
    return f"{e['odds_ratio']:.3f} | [{show(lo)}, {show(hi)}]"


def readme(d, res):
    tot = d.groupby(['format', 'delivery'])[['attempts', 'exact_correct', 'tolerant_correct']].sum()
    L = ['# Model 3: file upload vs inline, by format (delivery x format interaction)', '',
         'The [file-vs-inline tests](../../../file_vs_inline_tests/SUMMARY.md) found that uploading the table '
         'lowers strict accuracy overall (p = 0.0156), with almost all of the loss in CSV. But tested one format at a time, '
         'no format reached significance after Holm correction, so "the loss is CSV-specific" was descriptive. This '
         'model tests it directly as an interaction: **is the file effect for CSV different from the other formats?**', '',
         '## Data', '',
         '- November file stage, 12 tables (Titanic, red wine, medical x 80/400 rows x 2) x 4 formats x 2 deliveries '
         '= **96 cells of 18 attempts** (3 tasks x original/altered x 3 repeats, neutral description), from '
         '`analysis/november_exports/file_vs_inline_by_table_format.csv`.',
         '- Strict: API failures count as wrong (2 file attempts), as in the published contrast. Tolerant: the '
         'post-collection scoring that accepts numeric differences up to 1e-12.', '',
         '| Format | Inline strict | File strict | Inline tolerant | File tolerant |', '| --- | --- | --- | --- | --- |']
    for f in FORMATS:
        i, fl = tot.loc[(f, 'inline')], tot.loc[(f, 'file')]
        L.append(f'| {f} | {i.exact_correct}/{i.attempts} | {fl.exact_correct}/{fl.attempts} | '
                 f'{i.tolerant_correct}/{i.attempts} | {fl.tolerant_correct}/{fl.attempts} |')
    L += ['', '## Models', '',
          '- **Linear probability model (LPM):** percent correct in each cell ~ table x format fixed effects (48) + '
          'a separate file effect for each format. Each file effect is then the average matched file-minus-inline '
          'difference for that format, in percentage points. SEs are cluster-robust by table (12 clusters, t/F '
          'with 11 df).',
          '- **Firth logistic regression:** grouped binomial, logit P(correct) ~ table + format + a file effect for '
          'each format. Inline TXT and XML have zero errors, so ordinary logistic regression would give infinite '
          'estimates; Firth\'s penalty keeps them finite. Tests are penalized likelihood-ratio tests; intervals are '
          'profile penalized-likelihood 95% CIs for the odds ratio (file vs inline).',
          f'- alpha = {ALPHA}, two-sided. Hypotheses: **H0a** the file effect is the same for all four formats '
          '(3 df); **H0b** the CSV file effect equals the average of the other three (1 df); **H0c** no file effect '
          '(pooled, 1 df).', '']
    for s, label in (('strict', 'Strict scoring (main)'), ('tolerant', 'Precision-tolerant scoring (sensitivity)')):
        a, b = res[s]['lpm'], res[s]['firth']
        L += [f'## {label}', '', '### Effect of uploading, by format', '',
              '| Format | LPM file - inline (pp) | 95% CI | p | Firth odds ratio | 95% profile CI |',
              '| --- | --- | --- | --- | --- | --- |']
        for f in FORMATS:
            L.append(f"| {f} | {pp(a['per_format'][f])} | {odds(b['per_format'][f])} |")
        L.append(f"| *json/xml/txt pooled* | {pp(a['others_pooled'])} | {odds(b['csv_vs_other']['other'])} |")
        L.append(f"| *all four pooled* | {pp(a['pooled'])} | {odds(b['pooled'])} |")
        t, x = b['tests'], res[s]['exact']
        h, z = a['homogeneity'], a['no_file_effect']
        wald = lambda r: f"F({r['df_num']}, {r['df_den']:.0f}) = {r['F']:.2f}, {fmt_p_eq(r['p_value'])}"
        lr = lambda r: f"chi2({r['df']}) = {r['chi2']:.2f}, {fmt_p_eq(r['p_value'])}"
        L += ['', '### Tests', '',
              '| Hypothesis | LPM, cluster-robust | Exact sign-flip, per table | Firth, penalized LR |',
              '| --- | --- | --- | --- |',
              f"| H0a: same file effect in every format | {wald(h)}: {decision(h['reject_H0'])} | - | "
              f"{lr(t['homogeneity_3df'])}: {decision(t['homogeneity_3df']['reject_H0'])} |",
              f"| H0b: CSV file effect = average of the others | diff {a['csv_minus_others']['estimate']:+.2f} pp, "
              f"{fmt_p_eq(a['csv_minus_others']['p_value'])}: {decision(a['csv_minus_others']['p_value'] < ALPHA)} | "
              f"{x['worse']} tables worse / {x['better']} better, {fmt_p_eq(x['p_value'])}: {decision(x['reject_H0'])} | "
              f"{lr(t['csv_vs_others_1df'])}: {decision(t['csv_vs_others_1df']['reject_H0'])} |",
              f"| H0c: no file effect in any format | {wald(z)}: {decision(z['reject_H0'])} | - | "
              f"{lr(t['no_file_effect_4df'])}: {decision(t['no_file_effect_4df']['reject_H0'])} |",
              '', f"Exact sign-flip: {x['method']} of the 12 per-table CSV-minus-others contrasts (smallest attainable "
              f"p with {x['worse'] + x['better']} nonzero tables: {2 / 2 ** (x['worse'] + x['better']):.4f}). "
              f"Firth Pearson dispersion (full model): {b['pearson_dispersion']:.2f}.", '']
    pt = res['strict']['exact']['per_table']
    L += ['## Per-table file-minus-inline differences (strict, pp)', '',
          'Where the uncertainty comes from: the CSV loss is all-or-nothing by table.', '',
          '| Table | csv | json | xml | txt | csv minus others |', '| --- | --- | --- | --- | --- | --- |']
    for blk, r in pt.items():
        L.append(f"| {blk} | {r['csv']:+.1f} | {r['json']:+.1f} | {r['xml']:+.1f} | {r['txt']:+.1f} | "
                 f"{r['csv_minus_others']:+.1f} |")
    disp = max(res[s]['firth']['pearson_dispersion'] for s in SCORINGS)
    L += [''] + interpretation(res) + [
        '## Caveats', '',
        '- Exploratory and post-collection: the CSV concentration was seen before this model was chosen.',
        '- **Firth tests treat the 18 attempts in a cell as independent and the tables as fixed.** Repeats reuse the '
        f'same uploaded file, so attempts are not independent. The Pearson dispersion is {disp:.2f} at most, so there '
        'is no sign of extra variation *within* cells; the problem is *between* tables (CSV fails badly in some '
        'tables and not at all in others). Firth p-values describe these 12 tables and do not account for that '
        'table-to-table variation, so they are optimistic as statements about new tables.',
        '- The LPM and the exact sign-flip test treat the table as the unit and do generalize over tables, but 12 '
        'clusters is few: the cluster-robust t(11) test is approximate, and the exact test can do no better than '
        'its smallest attainable p.',
        '- The LPM can predict outside 0-100% and treats a 1-point change the same near 100% as near 50%; it is used '
        'here for its readable units and robust SEs, not as a model of the probability.',
        '- As in the source test, the comparison includes the provider\'s file processing (CSV goes through a '
        'spreadsheet path). The interaction shows that CSV uploads behave differently, not why.', '',
        '## Files', '',
        '- Script: `analysis/regression_models/file_inline_regression.py`. Run from the repository root: '
        '`uv run --locked python -m analysis.regression_models.file_inline_regression`',
        '- `results.json`: every number above. Firth fitting is in `../../common.py` and unit-tested in '
        '`../../test_common.py`.', '']
    return '\n'.join(L)


def interpretation(res):
    L = ['## Interpretation', '']
    for s, name in (('strict', 'Strict'), ('tolerant', 'Tolerant')):
        a, b, x = res[s]['lpm'], res[s]['firth'], res[s]['exact']
        verdicts = {'LPM': a['csv_minus_others']['p_value'] < ALPHA, 'exact sign-flip': x['reject_H0'],
                    'Firth': b['tests']['csv_vs_others_1df']['reject_H0']}
        yes = [k for k, v in verdicts.items() if v]
        no = [k for k, v in verdicts.items() if not v]
        both = lambda xs: ' and '.join(xs) if len(xs) < 3 else f'{xs[0]}, {xs[1]} and {xs[2]}'
        o = a['others_pooled']
        verdict = (f'significant by all three tests' if not no else
                   f'not significant by any test' if not yes else
                   f'significant by {both(yes)}, but not by {both(no)}')
        L.append(f"- **{name} scoring:** uploading cost CSV {-a['per_format']['csv']['estimate']:.1f} points, against "
                 f"{-o['estimate']:.2f} on average for JSON, XML and TXT. The CSV-vs-others difference (H0b) is "
                 f"{verdict} (LPM {fmt_p_eq(a['csv_minus_others']['p_value'])}, exact "
                 f"{fmt_p_eq(x['p_value'])}, Firth {fmt_p_eq(b['tests']['csv_vs_others_1df']['p_value'])}).")
    xs, xt = res['strict']['exact'], res['tolerant']['exact']
    floor = 2 / 2 ** (xs['worse'] + xs['better'])
    L += [f"- **Why the tests disagree:** CSV uploads lost 33-50 points in {xs['worse']} of the 12 tables and nothing "
          "in the rest. The average is large, but with only 12 uneven table-level values the cluster-robust LPM has "
          f"a wide interval, and the exact sign-flip test cannot go below p = {floor:.4f}. Firth is more decisive "
          "because it counts the 216 attempts per format as evidence and treats the 12 tables as fixed, so it does "
          "not allow for table-to-table variation (see caveats).",
          '- **What can be said:** in these 12 tables the file penalty is much larger for CSV than for the other '
          f"formats: of the {xs['worse'] + xs['better']} tables where the CSV-minus-others contrast is not zero, "
          f"{xs['worse']} are large losses and {xs['better']} is a small positive value (another format lost a "
          'little on upload). '
          f"Generalizing to new tables rests on the exact table-level test: p = {xs['p_value']:.4f} under strict "
          f"scoring (close to its floor of {floor:.4f}) and p = {xt['p_value']:.4f} under tolerant scoring. "
          'Evidence for the strict penalty is moderate; for the tolerant one it is suggestive only. More tables, not '
          'more repeats, would settle it.',
          '- The other three formats lose under half a point on average when uploaded, and no single format other '
          'than CSV is distinguishable from no effect.', '']
    return L


def main():
    d = load()
    res = {s: dict(lpm=lpm(d, col), firth=firth(d, col), exact=exact_tests(d, col)) for s, col in SCORINGS.items()}
    write_json(OUT / 'results.json', dict(
        status='post-collection exploratory regression; no API calls', source=str(SOURCE.relative_to(ROOT)),
        n_cells=len(d), attempts_per_cell=18, clusters=int(d.block.nunique()), results=res))
    text = readme(d, res)
    (OUT / 'README.md').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
