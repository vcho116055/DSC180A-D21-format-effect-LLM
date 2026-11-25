# Model 3: file upload vs inline, by format (delivery x format interaction)

The [file-vs-inline tests](../../../file_vs_inline_tests/SUMMARY.md) found that uploading the table lowers strict accuracy overall (p = 0.0156), with almost all of the loss in CSV. But tested one format at a time, no format reached significance after Holm correction, so "the loss is CSV-specific" was descriptive. This model tests it directly as an interaction: **is the file effect for CSV different from the other formats?**

## Data

- November file stage, 12 tables (Titanic, red wine, medical x 80/400 rows x 2) x 4 formats x 2 deliveries = **96 cells of 18 attempts** (3 tasks x original/altered x 3 repeats, neutral description), from `analysis/november_exports/file_vs_inline_by_table_format.csv`.
- Strict: API failures count as wrong (2 file attempts), as in the published contrast. Tolerant: the post-collection scoring that accepts numeric differences up to 1e-12.

| Format | Inline strict | File strict | Inline tolerant | File tolerant |
| --- | --- | --- | --- | --- |
| csv | 215/216 | 167/216 | 215/216 | 184/216 |
| json | 215/216 | 214/216 | 215/216 | 214/216 |
| xml | 216/216 | 215/216 | 216/216 | 215/216 |
| txt | 216/216 | 215/216 | 216/216 | 215/216 |

## Models

- **Linear probability model (LPM):** percent correct in each cell ~ table x format fixed effects (48) + a separate file effect for each format. Each file effect is then the average matched file-minus-inline difference for that format, in percentage points. SEs are cluster-robust by table (12 clusters, t/F with 11 df).
- **Firth logistic regression:** grouped binomial, logit P(correct) ~ table + format + a file effect for each format. Inline TXT and XML have zero errors, so ordinary logistic regression would give infinite estimates; Firth's penalty keeps them finite. Tests are penalized likelihood-ratio tests; intervals are profile penalized-likelihood 95% CIs for the odds ratio (file vs inline).
- alpha = 0.05, two-sided. Hypotheses: **H0a** the file effect is the same for all four formats (3 df); **H0b** the CSV file effect equals the average of the other three (1 df); **H0c** no file effect (pooled, 1 df).

## Strict scoring (main)

### Effect of uploading, by format

| Format | LPM file - inline (pp) | 95% CI | p | Firth odds ratio | 95% profile CI |
| --- | --- | --- | --- | --- | --- |
| csv | -22.22 | [-44.34, -0.11] | 0.0491 | 0.018 | [0.002, 0.069] |
| json | -0.46 | [-3.93, +3.00] | 0.7743 | 0.595 | [0.054, 4.539] |
| xml | -0.46 | [-1.96, +1.03] | 0.5102 | 0.331 | [0.002, 6.260] |
| txt | -0.46 | [-1.96, +1.03] | 0.5102 | 0.331 | [0.002, 6.260] |
| *json/xml/txt pooled* | -0.46 | [-1.77, +0.84] | 0.4508 | 0.331 | [0.033, 1.797] |
| *all four pooled* | -5.90 | [-11.76, -0.05] | 0.0484 | 0.029 | [0.006, 0.089] |

### Tests

| Hypothesis | LPM, cluster-robust | Exact sign-flip, per table | Firth, penalized LR |
| --- | --- | --- | --- |
| H0a: same file effect in every format | F(3, 11) = 2.12, p = 0.1553: Fail to reject H0 | - | chi2(3) = 7.91, p = 0.0478: **Reject H0** |
| H0b: CSV file effect = average of the others | diff -21.76 pp, p = 0.0505: Fail to reject H0 | 6 tables worse / 1 better, p = 0.0312: **Reject H0** | chi2(1) = 5.58, p = 0.0182: **Reject H0** |
| H0c: no file effect in any format | F(4, 11) = 1.75, p = 0.2089: Fail to reject H0 | - | chi2(4) = 70.85, p < 0.0001: **Reject H0** |

Exact sign-flip: exact (128 sign assignments) of the 12 per-table CSV-minus-others contrasts (smallest attainable p with 7 nonzero tables: 0.0156). Firth Pearson dispersion (full model): 0.78.

## Precision-tolerant scoring (sensitivity)

### Effect of uploading, by format

| Format | LPM file - inline (pp) | 95% CI | p | Firth odds ratio | 95% profile CI |
| --- | --- | --- | --- | --- | --- |
| csv | -14.35 | [-33.56, +4.86] | 0.1284 | 0.030 | [0.003, 0.118] |
| json | -0.46 | [-3.93, +3.00] | 0.7743 | 0.593 | [0.053, 4.551] |
| xml | -0.46 | [-1.96, +1.03] | 0.5102 | 0.329 | [0.002, 6.265] |
| txt | -0.46 | [-1.96, +1.03] | 0.5102 | 0.329 | [0.002, 6.265] |
| *json/xml/txt pooled* | -0.46 | [-1.77, +0.84] | 0.4508 | 0.330 | [0.033, 1.795] |
| *all four pooled* | -3.94 | [-9.00, +1.13] | 0.1151 | 0.047 | [0.009, 0.148] |

### Tests

| Hypothesis | LPM, cluster-robust | Exact sign-flip, per table | Firth, penalized LR |
| --- | --- | --- | --- |
| H0a: same file effect in every format | F(3, 11) = 0.99, p = 0.4337: Fail to reject H0 | - | chi2(3) = 5.76, p = 0.1238: Fail to reject H0 |
| H0b: CSV file effect = average of the others | diff -13.89 pp, p = 0.1365: Fail to reject H0 | 5 tables worse / 1 better, p = 0.0625: Fail to reject H0 | chi2(1) = 4.13, p = 0.0422: **Reject H0** |
| H0c: no file effect in any format | F(4, 11) = 1.27, p = 0.3400: Fail to reject H0 | - | chi2(4) = 42.78, p < 0.0001: **Reject H0** |

Exact sign-flip: exact (64 sign assignments) of the 12 per-table CSV-minus-others contrasts (smallest attainable p with 6 nonzero tables: 0.0312). Firth Pearson dispersion (full model): 0.69.

## Per-table file-minus-inline differences (strict, pp)

Where the uncertainty comes from: the CSV loss is all-or-nothing by table.

| Table | csv | json | xml | txt | csv minus others |
| --- | --- | --- | --- | --- | --- |
| core_medical_400_b0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| core_medical_400_b1 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| core_medical_80_b0 | +0.0 | +0.0 | -5.6 | +0.0 | +1.9 |
| core_medical_80_b1 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| core_redwine_400_b0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| core_redwine_400_b1 | -50.0 | +0.0 | +0.0 | +0.0 | -50.0 |
| core_redwine_80_b0 | +0.0 | +0.0 | +0.0 | +0.0 | +0.0 |
| core_redwine_80_b1 | -50.0 | +0.0 | +0.0 | -5.6 | -48.1 |
| core_titanic_400_b0 | -33.3 | +5.6 | +0.0 | +0.0 | -35.2 |
| core_titanic_400_b1 | -44.4 | +0.0 | +0.0 | +0.0 | -44.4 |
| core_titanic_80_b0 | -50.0 | -11.1 | +0.0 | +0.0 | -46.3 |
| core_titanic_80_b1 | -38.9 | +0.0 | +0.0 | +0.0 | -38.9 |

## Interpretation

- **Strict scoring:** uploading cost CSV 22.2 points, against 0.46 on average for JSON, XML and TXT. The CSV-vs-others difference (H0b) is significant by exact sign-flip and Firth, but not by LPM (LPM p = 0.0505, exact p = 0.0312, Firth p = 0.0182).
- **Tolerant scoring:** uploading cost CSV 14.4 points, against 0.46 on average for JSON, XML and TXT. The CSV-vs-others difference (H0b) is significant by Firth, but not by LPM and exact sign-flip (LPM p = 0.1365, exact p = 0.0625, Firth p = 0.0422).
- **Why the tests disagree:** CSV uploads lost 33-50 points in 6 of the 12 tables and nothing in the rest. The average is large, but with only 12 uneven table-level values the cluster-robust LPM has a wide interval, and the exact sign-flip test cannot go below p = 0.0156. Firth is more decisive because it counts the 216 attempts per format as evidence and treats the 12 tables as fixed, so it does not allow for table-to-table variation (see caveats).
- **What can be said:** in these 12 tables the file penalty is much larger for CSV than for the other formats: of the 7 tables where the CSV-minus-others contrast is not zero, 6 are large losses and 1 is a small positive value (another format lost a little on upload). Generalizing to new tables rests on the exact table-level test: p = 0.0312 under strict scoring (close to its floor of 0.0156) and p = 0.0625 under tolerant scoring. Evidence for the strict penalty is moderate; for the tolerant one it is suggestive only. More tables, not more repeats, would settle it.
- The other three formats lose under half a point on average when uploaded, and no single format other than CSV is distinguishable from no effect.

## Caveats

- Exploratory and post-collection: the CSV concentration was seen before this model was chosen.
- **Firth tests treat the 18 attempts in a cell as independent and the tables as fixed.** Repeats reuse the same uploaded file, so attempts are not independent. The Pearson dispersion is 0.78 at most, so there is no sign of extra variation *within* cells; the problem is *between* tables (CSV fails badly in some tables and not at all in others). Firth p-values describe these 12 tables and do not account for that table-to-table variation, so they are optimistic as statements about new tables.
- The LPM and the exact sign-flip test treat the table as the unit and do generalize over tables, but 12 clusters is few: the cluster-robust t(11) test is approximate, and the exact test can do no better than its smallest attainable p.
- The LPM can predict outside 0-100% and treats a 1-point change the same near 100% as near 50%; it is used here for its readable units and robust SEs, not as a model of the probability.
- As in the source test, the comparison includes the provider's file processing (CSV goes through a spreadsheet path). The interaction shows that CSV uploads behave differently, not why.

## Files

- Script: `analysis/regression_models/file_inline_regression.py`. Run from the repository root: `uv run --locked python -m analysis.regression_models.file_inline_regression`
- `results.json`: every number above. Firth fitting is in `../../common.py` and unit-tested in `../../test_common.py`.
