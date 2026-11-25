"""Model 4. Round 2 lookup, one row per call: format, description cue and value version on output tokens.

Data: the published results/week4_lookup/scored_requests.csv (Oct 21: Titanic, red wine, medical) and
results/round2_newdata/scored_requests.csv (Oct 25: IBM, avocado, credit card), main stage only:
36 sampled tables (40/200 rows) x 4 formats x named/neutral cue x original/altered values = 576 calls,
all completed and all correct. Accuracy has no variation, so only output tokens are modeled.

Outcome log(output tokens); a coefficient b is a 100 * (exp(b) - 1) percent change.
  A  table fixed effects + format + cue + version (cluster-robust by table, 36 clusters, t/F with 35 df)
  B  each of cue, version, table size and study as a moderator of the format effect (H0: format effect equal)
  C  all four moderators together
  D  linear mixed model, random intercept per table, with table size and dataset as fixed effects
     (these vary only between tables, so the fixed-effects model cannot estimate them)

Usage (from the repository root):
    uv run --locked python -m analysis.regression_models.round2_call_regression
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from analysis.regression_models.common import (
    ALPHA, OTHERS, ROOT, assemble, coef_table, contrast, decision, dummies, fixed_effects, fmt_p, fmt_p_eq, interact,
    joint_test, ols_cluster, pct, pct_row, write_json)

SOURCES = {'oct21': ROOT / 'results/week4_lookup/scored_requests.csv',
           'oct25': ROOT / 'results/round2_newdata/scored_requests.csv'}
OUT = ROOT / 'analysis/regression_models/results/round2_call_regression'
MODERATORS = {'cue': ('named', 'neutral'), 'version': ('original', 'altered'), 'n_rows': ('40', '200'),
              'study': ('oct21', 'oct25')}
NAMES = {'cue': 'Description cue', 'version': 'Value version', 'n_rows': 'Table size (rows)', 'study': 'Study'}


def load():
    d = pd.concat([pd.read_csv(p).assign(study=s) for s, p in SOURCES.items()], ignore_index=True)
    d = d[d.stage == 'main'].reset_index(drop=True)
    assert len(d) == 576 and d.block.nunique() == 36 and (d.status == 'completed').all()
    assert (d.groupby(['block', 'format']).size() == 4).all()
    d['n_rows'] = d.n_rows.astype(int).astype(str)
    d['log_out'] = np.log(d.output_tokens)
    return d


def fmt_dummies(d):
    return dummies(d.format, OTHERS, '')


def covariates(d):
    return pd.DataFrame({'cue=neutral': (d.cue == 'neutral') * 1.0, 'version=altered': (d.version == 'altered') * 1.0})


def fit_main(d):
    fit = ols_cluster(d.log_out, assemble(fmt_dummies(d), covariates(d), fixed_effects(d.block)), d.block)
    names = list(OTHERS) + ['cue=neutral', 'version=altered']
    return fit, {k: pct_row(contrast(fit, {k: 1})) for k in names}


def fit_by(d, g):
    levels = MODERATORS[g]
    cov = covariates(d)
    if g in ('cue', 'version'):
        cov = cov.drop(columns=[f'{g}={levels[1]}'])
        main_g = dummies(d[g], levels[1:], f'{g}=')  # the moderator's own main effect
    else:
        main_g = pd.DataFrame(index=d.index)        # constant within table: absorbed by the table effects
    X = assemble(interact(fmt_dummies(d), dummies(d[g], levels, f'{g}=')), main_g, cov, fixed_effects(d.block))
    fit = ols_cluster(d.log_out, X, d.block)
    effects = {lvl: {f: pct_row(contrast(fit, {f'{f}:{g}={lvl}': 1})) for f in OTHERS} for lvl in levels}
    rows = [{f'{f}:{g}={levels[1]}': 1, f'{f}:{g}={levels[0]}': -1} for f in OTHERS]
    return dict(effects=effects, homogeneity=joint_test(fit, rows))


def fit_all(d):
    F = fmt_dummies(d)
    families = {g: interact(F, dummies(d[g], MODERATORS[g][1:], f'{g}=')) for g in MODERATORS}
    X = assemble(F, covariates(d), *families.values(), fixed_effects(d.block))
    fit = ols_cluster(d.log_out, X, d.block)
    return {g: joint_test(fit, [{c: 1} for c in cols.columns]) for g, cols in families.items()}


def fit_mixed(d):
    data = d.assign(**{f: (d.format == f) * 1.0 for f in OTHERS},
                    neutral=(d.cue == 'neutral') * 1.0, altered=(d.version == 'altered') * 1.0,
                    rows200=(d.n_rows == '200') * 1.0)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        m = smf.mixedlm("log_out ~ json + xml + txt + neutral + altered + rows200 + C(dataset, Treatment('titanic'))",
                        data, groups='block').fit(reml=True)
    terms = {**{f: f for f in OTHERS}, 'cue=neutral': 'neutral', 'version=altered': 'altered', 'rows=200': 'rows200'}
    terms.update({f'dataset={k}': f"C(dataset, Treatment('titanic'))[T.{k}]"
                  for k in sorted(d.dataset.unique()) if k != 'titanic'})
    out = {k: dict(pct=pct(m.params[v]), log_estimate=float(m.params[v]), se=float(m.bse[v]),
                   p_value=float(m.pvalues[v])) for k, v in terms.items()}
    return out, dict(table_variance=float(m.cov_re.iloc[0, 0]), residual_variance=float(m.scale),
                     converged=bool(m.converged))


def cells(r):
    return f"{r['pct']:+.1f}% | [{r['ci95_pct'][0]:+.1f}, {r['ci95_pct'][1]:+.1f}] | {fmt_p(r['p_value'])}"


def readme(d, main, by, all_tests, mixed, mvar):
    means = d.pivot_table(index='study', columns='format', values='output_tokens', aggfunc='mean')
    means.loc['both'] = d.groupby('format').output_tokens.mean()
    L = ['# Model 4: Round 2 lookup calls - format, cue and version on output tokens', '',
         'Call-level regression on the two Round 2 lookup studies, the only studies with one published row per call. '
         'The [Round 2 format tests](../../../round2_format_tests/SUMMARY.md) averaged each table first and compared '
         'formats only. Here every call is a row, so the **description cue** (named vs neutral dataset description) and '
         'the **value version** (original vs altered values) enter as predictors alongside format, and each can be '
         'tested as a moderator of the format effect.', '',
         '## Data', '',
         '- Main stage of `results/week4_lookup/scored_requests.csv` (Oct 21: Titanic, red wine, medical) and '
         '`results/round2_newdata/scored_requests.csv` (Oct 25: IBM, avocado, credit card): 36 tables (40 or 200 rows) '
         'x 4 formats x 2 cues x 2 versions = **576 calls**, one call per combination (no repeats).',
         '- All 576 were completed and correct, so accuracy has no variation and is not modeled. Output tokens include '
         'hidden reasoning tokens.', '',
         'Mean output tokens per call:', '', '| Study | csv | json | xml | txt |', '| --- | --- | --- | --- | --- |']
    for s, r in means.iterrows():
        L.append(f'| {s} | ' + ' | '.join(f'{r[f]:.1f}' for f in ('csv', 'json', 'xml', 'txt')) + ' |')
    L += ['', '## Model', '',
          '- **Outcome:** log(output tokens). A coefficient b means 100 x (exp(b) - 1) percent more output tokens than '
          'the reference (CSV; named cue; original values).',
          '- **Table fixed effects (36):** every comparison is within a table, so dataset, size, study and table '
          'difficulty cannot bias format, cue or version effects.',
          f'- **Standard errors:** cluster-robust by table (36 clusters), t and F with 35 df. alpha = {ALPHA}, two-sided.',
          '- **Moderators:** cue, version, table size and study, each interacted with format; H0 for each: the format '
          'effect is the same at both levels (3-df Wald F test).',
          '- **Check:** a linear mixed model with a random intercept per table, which can also estimate table size and '
          'dataset (between-table factors).', '',
          '## A. Main effects', '',
          '| Term | Change in output tokens | 95% CI | p-value |', '| --- | --- | --- | --- |']
    labels = {'json': 'json vs csv', 'xml': 'xml vs csv', 'txt': 'txt vs csv', 'cue=neutral': 'neutral vs named cue',
              'version=altered': 'altered vs original values'}
    for k, lab in labels.items():
        L.append(f'| {lab} | {cells(main[k])} |')
    L += ['', '## B. Does the format effect depend on cue, version, size or study?', '',
          'One moderator at a time; the format effect is estimated separately at each level.', '']
    for g, res in by.items():
        h = res['homogeneity']
        L += [f"**{NAMES[g]}** - homogeneity F({h['df_num']}, {h['df_den']:.0f}) = {h['F']:.2f}, "
              f"{fmt_p_eq(h['p_value'])}: {decision(h['reject_H0'])}", '',
              '| Level | json vs csv | xml vs csv | txt vs csv |', '| --- | --- | --- | --- |']
        for lvl, eff in res['effects'].items():
            L.append(f'| {lvl} | ' + ' | '.join(
                f"{eff[f]['pct']:+.1f}% [{eff[f]['ci95_pct'][0]:+.1f}, {eff[f]['ci95_pct'][1]:+.1f}]"
                for f in OTHERS) + ' |')
        L.append('')
    L += ['## C. All moderators together', '',
          '| Interaction family | F | df | p-value | Decision |', '| --- | --- | --- | --- | --- |']
    for g, t in all_tests.items():
        L.append(f"| format x {NAMES[g].lower()} | {t['F']:.2f} | ({t['df_num']}, {t['df_den']:.0f}) | "
                 f"{fmt_p(t['p_value'])} | {decision(t['reject_H0'])} |")
    L += ['', '## D. Mixed-model check (adds between-table factors)', '',
          '| Term | Change (mixed model) | p-value | Change (fixed-effects model) |', '| --- | --- | --- | --- |']
    for k, r in mixed.items():
        fe = f"{main[k]['pct']:+.1f}%" if k in main else 'not estimable (constant within table)'
        lab = labels.get(k, k.replace('rows=200', '200 vs 40 rows').replace('dataset=', 'dataset: ') +
                         (' vs titanic' if k.startswith('dataset=') else ''))
        L.append(f"| {lab} | {r['pct']:+.1f}% | {fmt_p(r['p_value'])} | {fe} |")
    L += ['', f"Variance (log scale): between tables {mvar['table_variance']:.4f}, residual {mvar['residual_variance']:.4f}. "
          f"Converged: {mvar['converged']}. Dataset is reported against Titanic; with six datasets and 36 tables, "
          'dataset and study effects are descriptive.', '']
    L += interpretation(main, by, all_tests, mixed) + [
        '## Caveats', '',
        '- Exploratory and post-collection; the CSV result was known before this model was fit.',
        '- One call per combination, so call-to-call noise and true cue/version effects share the residual; the '
        'November study (Model 1) has three repeats but only per-table means are published.',
        '- The two studies differ in date and SDK version as well as datasets; "study" is not a clean factor.',
        '- 36 clusters; output tokens include reasoning tokens; format and input length are confounded '
        '(see [Model 2](../input_length_regression/README.md)).', '',
        '## Files', '',
        '- Script: `analysis/regression_models/round2_call_regression.py`. Run from the repository root: '
        '`uv run --locked python -m analysis.regression_models.round2_call_regression`',
        '- `results.json`: every number above. `coefficients_main.csv`: model A (table effects omitted).', '']
    return '\n'.join(L)


def november_size_gaps():
    """Model 1's average reduction vs CSV by table size (November), for the cross-study comparison."""
    from analysis.regression_models import token_format_regression as m1
    eff = m1.fit_by(m1.load(), 'n_rows')['effects']
    return {lvl: float(np.mean([-e[f]['pct'] for f in OTHERS])) for lvl, e in eff.items()}


def interpretation(main, by, all_tests, mixed):
    nov = november_size_gaps()
    red = [-main[f]['pct'] for f in OTHERS]
    nsig = sum(main[f]['p_value'] < ALPHA for f in OTHERS)
    cue, ver = main['cue=neutral'], main['version=altered']
    mods = [NAMES[g].lower() for g, r in by.items() if r['homogeneity']['reject_H0']]
    adj = [NAMES[g].lower() for g, r in all_tests.items() if r['reject_H0']]
    word = lambda r: 'significant' if r['p_value'] < ALPHA else 'not significant'
    gap = {lvl: np.mean([-e[f]['pct'] for f in OTHERS]) for lvl, e in by['n_rows']['effects'].items()}
    L = ['## Interpretation', '',
         f"- **Format:** with cue and version held fixed, JSON, XML and TXT give {min(red):.0f}-{max(red):.0f}% fewer "
         f"output tokens than CSV ({nsig}/3 significant). This matches the table-averaged Round 2 test and the "
         'November result (Model 1), now at the call level.',
         f"- **Cue and version:** a neutral description changes output tokens by {cue['pct']:+.1f}% ({word(cue)}, "
         f"{fmt_p_eq(cue['p_value'])}); altered values change them by {ver['pct']:+.1f}% ({word(ver)}, "
         f"{fmt_p_eq(ver['p_value'])}). These are two of five unadjusted main-effect tests, chosen after the data "
         'were seen, so a p-value near 0.05 is weak evidence. Neither changes the format effect (section B).']
    if mods or adj:
        L.append('- **Moderation:** one moderator at a time, the format effect differs by ' + (', '.join(mods) or 'none')
                 + '; with all four together, by ' + (', '.join(adj) or 'none') + '.')
    else:
        L.append('- **No detectable moderation** by cue, version, table size or study.')
    L += [f"- **Table size does not moderate consistently across studies.** Here the average gap vs CSV is "
          f"{gap['40']:.0f}% in 40-row tables and {gap['200']:.0f}% in 200-row tables, so it "
          f"{'shrinks' if gap['200'] < gap['40'] else 'grows'} with size. In the November study (Model 1) it "
          f"{'grows' if nov['400'] > nov['80'] else 'shrinks'} with size ({nov['80']:.0f}% at 80 rows, "
          f"{nov['400']:.0f}% at 400). Sizes, tasks and datasets differ between the studies, so this is not a direct "
          'contradiction, but the size interaction should not be reported as a general finding.',
          f"- Table size itself (mixed model): 200-row tables give {mixed['rows=200']['pct']:+.1f}% output tokens vs "
          f"40-row ({fmt_p_eq(mixed['rows=200']['p_value'])}).",
          '- Mixed-model p-values (section D) are model-based and smaller than the cluster-robust ones; the '
          'cluster-robust results in A-C are the primary ones.', '']
    return L


def main():
    d = load()
    fit, main_eff = fit_main(d)
    by = {g: fit_by(d, g) for g in MODERATORS}
    all_tests = fit_all(d)
    mixed, mvar = fit_mixed(d)
    OUT.mkdir(parents=True, exist_ok=True)
    ct = coef_table(fit)
    ct[~ct.index.str.startswith('fe_')].round(6).to_csv(OUT / 'coefficients_main.csv')
    write_json(OUT / 'results.json', dict(
        status='post-collection exploratory regression; no API calls',
        sources=[str(p.relative_to(ROOT)) for p in SOURCES.values()], n_obs=len(d), clusters=int(d.block.nunique()),
        outcome='log(output tokens per call)', fixed_effects='table (36)', se='cluster-robust by table (CR1)',
        A_main_effects=main_eff, B_one_moderator=by, C_all_moderators=all_tests,
        D_mixed_model=dict(effects=mixed, variance=mvar)))
    text = readme(d, main_eff, by, all_tests, mixed, mvar)
    (OUT / 'README.md').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
