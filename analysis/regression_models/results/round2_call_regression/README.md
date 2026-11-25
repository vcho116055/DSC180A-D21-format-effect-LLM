# Model 4: Round 2 lookup calls - format, cue and version on output tokens

Call-level regression on the two Round 2 lookup studies, the only studies with one published row per call. The [Round 2 format tests](../../../round2_format_tests/SUMMARY.md) averaged each table first and compared formats only. Here every call is a row, so the **description cue** (named vs neutral dataset description) and the **value version** (original vs altered values) enter as predictors alongside format, and each can be tested as a moderator of the format effect.

## Data

- Main stage of `results/week4_lookup/scored_requests.csv` (Oct 21: Titanic, red wine, medical) and `results/round2_newdata/scored_requests.csv` (Oct 25: IBM, avocado, credit card): 36 tables (40 or 200 rows) x 4 formats x 2 cues x 2 versions = **576 calls**, one call per combination (no repeats).
- All 576 were completed and correct, so accuracy has no variation and is not modeled. Output tokens include hidden reasoning tokens.

Mean output tokens per call:

| Study | csv | json | xml | txt |
| --- | --- | --- | --- | --- |
| oct21 | 69.1 | 55.4 | 51.2 | 58.4 |
| oct25 | 68.9 | 61.8 | 58.6 | 62.6 |
| both | 69.0 | 58.6 | 54.9 | 60.5 |

## Model

- **Outcome:** log(output tokens). A coefficient b means 100 x (exp(b) - 1) percent more output tokens than the reference (CSV; named cue; original values).
- **Table fixed effects (36):** every comparison is within a table, so dataset, size, study and table difficulty cannot bias format, cue or version effects.
- **Standard errors:** cluster-robust by table (36 clusters), t and F with 35 df. alpha = 0.05, two-sided.
- **Moderators:** cue, version, table size and study, each interacted with format; H0 for each: the format effect is the same at both levels (3-df Wald F test).
- **Check:** a linear mixed model with a random intercept per table, which can also estimate table size and dataset (between-table factors).

## A. Main effects

| Term | Change in output tokens | 95% CI | p-value |
| --- | --- | --- | --- |
| json vs csv | -16.6% | [-23.1, -9.5] | <0.0001 |
| xml vs csv | -22.2% | [-28.8, -15.1] | <0.0001 |
| txt vs csv | -12.1% | [-19.1, -4.5] | 0.0033 |
| neutral vs named cue | -5.2% | [-10.3, +0.1] | 0.0553 |
| altered vs original values | +5.9% | [+0.5, +11.5] | 0.0328 |

## B. Does the format effect depend on cue, version, size or study?

One moderator at a time; the format effect is estimated separately at each level.

**Description cue** - homogeneity F(3, 35) = 1.51, p = 0.2285: Fail to reject H0

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| named | -17.7% [-25.5, -9.1] | -18.8% [-26.9, -9.8] | -14.5% [-22.6, -5.7] |
| neutral | -15.4% [-24.7, -5.0] | -25.5% [-34.0, -15.9] | -9.6% [-18.9, +0.9] |

**Value version** - homogeneity F(3, 35) = 0.61, p = 0.6158: Fail to reject H0

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| original | -16.8% [-26.7, -5.6] | -25.9% [-35.4, -15.1] | -12.6% [-21.7, -2.6] |
| altered | -16.3% [-23.6, -8.4] | -18.4% [-26.4, -9.6] | -11.5% [-20.2, -1.8] |

**Table size (rows)** - homogeneity F(3, 35) = 3.72, p = 0.0202: **Reject H0**

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| 40 | -24.2% [-33.2, -13.9] | -27.3% [-35.8, -17.6] | -11.2% [-22.0, +1.1] |
| 200 | -8.2% [-15.2, -0.7] | -16.9% [-25.9, -6.7] | -12.9% [-21.5, -3.5] |

**Study** - homogeneity F(3, 35) = 1.47, p = 0.2387: Fail to reject H0

| Level | json vs csv | xml vs csv | txt vs csv |
| --- | --- | --- | --- |
| oct21 | -21.8% [-31.3, -11.0] | -28.5% [-37.4, -18.3] | -16.4% [-27.3, -3.8] |
| oct25 | -11.0% [-18.6, -2.6] | -15.5% [-23.6, -6.5] | -7.6% [-14.8, +0.3] |

## C. All moderators together

| Interaction family | F | df | p-value | Decision |
| --- | --- | --- | --- | --- |
| format x description cue | 1.49 | (3, 35) | 0.2351 | Fail to reject H0 |
| format x value version | 0.60 | (3, 35) | 0.6223 | Fail to reject H0 |
| format x table size (rows) | 3.92 | (3, 35) | 0.0164 | **Reject H0** |
| format x study | 1.67 | (3, 35) | 0.1910 | Fail to reject H0 |

## D. Mixed-model check (adds between-table factors)

| Term | Change (mixed model) | p-value | Change (fixed-effects model) |
| --- | --- | --- | --- |
| json vs csv | -16.6% | <0.0001 | -16.6% |
| xml vs csv | -22.2% | <0.0001 | -22.2% |
| txt vs csv | -12.1% | 0.0002 | -12.1% |
| neutral vs named cue | -5.2% | 0.0296 | -5.2% |
| altered vs original values | +5.9% | 0.0212 | +5.9% |
| 200 vs 40 rows | +27.7% | <0.0001 | not estimable (constant within table) |
| dataset: avocado vs titanic | +11.4% | 0.0347 | not estimable (constant within table) |
| dataset: creditcard vs titanic | +23.9% | <0.0001 | not estimable (constant within table) |
| dataset: ibm vs titanic | +9.5% | 0.0759 | not estimable (constant within table) |
| dataset: medical vs titanic | +10.4% | 0.0527 | not estimable (constant within table) |
| dataset: redwine vs titanic | +3.6% | 0.4930 | not estimable (constant within table) |

Variance (log scale): between tables 0.0023, residual 0.0882. Converged: True. Dataset is reported against Titanic; with six datasets and 36 tables, dataset and study effects are descriptive.

## Interpretation

- **Format:** with cue and version held fixed, JSON, XML and TXT give 12-22% fewer output tokens than CSV (3/3 significant). This matches the table-averaged Round 2 test and the November result (Model 1), now at the call level.
- **Cue and version:** a neutral description changes output tokens by -5.2% (not significant, p = 0.0553); altered values change them by +5.9% (significant, p = 0.0328). These are two of five unadjusted main-effect tests, chosen after the data were seen, so a p-value near 0.05 is weak evidence. Neither changes the format effect (section B).
- **Moderation:** one moderator at a time, the format effect differs by table size (rows); with all four together, by table size (rows).
- **Table size does not moderate consistently across studies.** Here the average gap vs CSV is 21% in 40-row tables and 13% in 200-row tables, so it shrinks with size. In the November study (Model 1) it grows with size (12% at 80 rows, 19% at 400). Sizes, tasks and datasets differ between the studies, so this is not a direct contradiction, but the size interaction should not be reported as a general finding.
- Table size itself (mixed model): 200-row tables give +27.7% output tokens vs 40-row (p < 0.0001).
- Mixed-model p-values (section D) are model-based and smaller than the cluster-robust ones; the cluster-robust results in A-C are the primary ones.

## Caveats

- Exploratory and post-collection; the CSV result was known before this model was fit.
- One call per combination, so call-to-call noise and true cue/version effects share the residual; the November study (Model 1) has three repeats but only per-table means are published.
- The two studies differ in date and SDK version as well as datasets; "study" is not a clean factor.
- 36 clusters; output tokens include reasoning tokens; format and input length are confounded (see [Model 2](../input_length_regression/README.md)).

## Files

- Script: `analysis/regression_models/round2_call_regression.py`. Run from the repository root: `uv run --locked python -m analysis.regression_models.round2_call_regression`
- `results.json`: every number above. `coefficients_main.csv`: model A (table effects omitted).
