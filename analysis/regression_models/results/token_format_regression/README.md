# Model 1: output tokens by format, with task, size and dataset moderators

Regression version of the November output-token test in [`../../../november_token_tests/`](../../../november_token_tests/SUMMARY.md). That test showed CSV gives the most output tokens; this model estimates **how large the gap is in percent**, and **whether it changes with task, table size or dataset**.

## Data

- November primary stage, 36 sampled tables (Titanic, red wine, medical x 80/400 rows x 6) x 3 tasks (direct, attribute, join) x 4 formats = **432 per-table means** from `analysis/november_exports/output_tokens_by_table_task_format.csv`. Each mean covers 12 calls (original/altered x named/neutral x 3 repeats); one cell has 11 after an API error.
- Output tokens include hidden reasoning tokens.

Observed mean output tokens (average of per-table means):

| Task | csv | json | xml | txt |
| --- | --- | --- | --- | --- |
| direct | 91.9 | 79.9 | 76.8 | 81.0 |
| attribute | 181.2 | 147.3 | 145.9 | 139.6 |
| join | 199.2 | 173.6 | 170.3 | 167.7 |
| all tasks | 157.4 | 133.6 | 131.0 | 129.4 |

## Model

- **Outcome:** log(mean output tokens). A coefficient b means output tokens are 100 x (exp(b) - 1) percent higher than CSV.
- **Fixed effects for every table x task cell (108).** Format effects come only from comparing formats on the same table and task, so dataset, size, task and table difficulty cannot bias them.
- **Standard errors:** cluster-robust by table (36 clusters); t and F tests use 35 denominator df. This allows any correlation among the 12 values from the same table.
- **alpha = 0.05**, two-sided. Moderator tests are Wald F tests of the interaction terms.
- **Check:** a linear mixed model with random intercepts for table and for table x task (REML), with task, size and dataset as fixed main effects.

## A. Average format effect (vs CSV)

H0: the format coefficient is 0 (same output tokens as CSV).

| Format | Change vs CSV | 95% CI | p-value |
| --- | --- | --- | --- |
| json | -14.2% | [-17.2, -11.1] | <0.0001 |
| xml | -16.6% | [-19.9, -13.1] | <0.0001 |
| txt | -16.4% | [-19.4, -13.3] | <0.0001 |

## B. Does the CSV gap depend on task, size or dataset?

One moderator at a time. The format effect is estimated separately in each level; H0 (homogeneity): the three format effects are the same in every level.

**Task** - homogeneity F(6, 35) = 10.45, p < 0.0001: **Reject H0**

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| direct | -13.5% [-16.7, -10.1] | -16.8% [-20.9, -12.6] | -11.9% [-14.3, -9.5] |
| attribute | -17.6% [-22.3, -12.7] | -19.0% [-24.6, -13.0] | -22.2% [-26.9, -17.3] |
| join | -11.5% [-15.7, -7.0] | -13.8% [-17.4, -10.0] | -14.7% [-18.4, -10.9] |

**Table size (rows)** - homogeneity F(3, 35) = 2.39, p = 0.0853: Fail to reject H0

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| 80 | -10.8% [-13.2, -8.2] | -12.9% [-17.0, -8.5] | -12.8% [-16.1, -9.4] |
| 400 | -17.6% [-22.2, -12.7] | -20.1% [-24.5, -15.4] | -19.8% [-23.9, -15.5] |

**Dataset** - homogeneity F(6, 35) = 3.74, p = 0.0056: **Reject H0**

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| medical | -9.8% [-13.4, -6.1] | -12.7% [-16.2, -9.2] | -13.3% [-16.2, -10.2] |
| redwine | -13.8% [-18.6, -8.7] | -12.8% [-16.7, -8.7] | -13.1% [-17.9, -8.0] |
| titanic | -18.8% [-23.8, -13.6] | -23.7% [-29.4, -17.6] | -22.5% [-27.0, -17.7] |

## C. All moderators together

Format x task, format x size and format x dataset in one model, each family tested adjusting for the others. H0: that family of interactions is 0.

| Interaction family | F | df | p-value | Decision |
| --- | --- | --- | --- | --- |
| format x task | 10.15 | (6, 35) | <0.0001 | **Reject H0** |
| format x table size (rows) | 4.13 | (3, 35) | 0.0131 | **Reject H0** |
| format x dataset | 4.22 | (6, 35) | 0.0027 | **Reject H0** |

## D. Mixed-model check

| Format | Change vs CSV (fixed-effects model) | Change vs CSV (mixed model) | Mixed-model p |
| --- | --- | --- | --- |
| json | -14.2% | -14.2% | <0.0001 |
| xml | -16.6% | -16.6% | <0.0001 |
| txt | -16.4% | -16.4% | <0.0001 |

Variance components (log scale): table 0.0041, table x task 0.0115, residual 0.0064. Converged: True. The design is balanced, so the two models should agree closely on format.

## Interpretation

- **CSV produces more output tokens than every other format.** Within the same table and task, JSON, XML and TXT produce 14-17% fewer output tokens than CSV (3/3 significant at 0.05).
- **The size of the gap is not constant.** One moderator at a time, homogeneity is rejected for task, dataset; with all three in one model, for task, table size, dataset.
  - By task: the average reduction vs CSV is largest for attribute (20%) and smallest for join (13%).
  - By table size: the average reduction vs CSV is largest for 400-row tables (19%) and smallest for 80-row tables (12%).
  - By dataset: the average reduction vs CSV is largest for titanic (22%) and smallest for medical (12%).
- In every level of every moderator the point estimate is a reduction relative to CSV, so the direction is consistent even where its size varies.

## Caveats

- Exploratory, post-collection; the direction of the CSV effect was known from Round 2 and the November permutation tests before this model was fit.
- Format and input length are confounded (CSV prompts are the shortest); Model 2 ([`../input_length_regression/`](../input_length_regression/README.md)) looks at that.
- Only 36 clusters: cluster-robust tests are approximate, and the 6-df moderator tests use a 35-df denominator. Moderator results are descriptive about these three sources.
- The size moderation does not carry over to Round 2: there the CSV gap is smaller in the larger (200-row) tables, not larger ([Model 4](../round2_call_regression/README.md)). Treat it as specific to this study.
- Per-table means average over cue, version and repeats; those factors are modeled for Round 2 in [`../round2_call_regression/`](../round2_call_regression/README.md).

## Files

- Script: `analysis/regression_models/token_format_regression.py`. Run from the repository root: `uv run --locked python -m analysis.regression_models.token_format_regression`
- `results.json`: every number above. `coefficients_main.csv`: model A coefficients (cell fixed effects omitted).
