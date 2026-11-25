# Model 2: does input length explain the CSV output-token gap?

CSV prompts are the shortest and CSV produces the most output tokens ([Model 1](../token_format_regression/README.md)). Could input length, not format, be the cause? Input length is fixed by the serialization, so the two cannot be fully separated. This model uses the variation that exists, and says what it can and cannot show.

## Data

- The same 432 per-table means as Model 1 (36 November tables x 3 tasks x 4 formats), from `analysis/november_exports/output_tokens_by_table_task_format.csv`, which also has mean input tokens.
- Mean input length relative to CSV, same table and task: json 1.80x, xml 2.75x, txt 1.94x.

## Model

- **Outcome** log(mean output tokens); **predictor** log(mean input tokens). The slope is an elasticity: the percent change in output for a 1% longer input.
- **Standard errors** cluster-robust by table (36 clusters), t and F with 35 df; alpha = 0.05, two-sided.
- **W (within table and task):** fixed effects for each of the 108 table x task cells. Inside a cell, input length changes only because the format changes, so length and format carry almost the same information.
- **S (across table sizes):** fixed effects for format x task (12) and dataset. Within one format and task, input length varies because tables have 80 or 400 rows. The slope says how output scales with input when the format is held fixed, and the format terms become **length-adjusted** format effects.

## W. Within the same table and task

| Model | Elasticity | 95% CI | p-value |
| --- | --- | --- | --- |
| length only | -0.195 | [-0.236, -0.155] | <0.0001 |
| length + format | -0.676 | [-1.070, -0.281] | 0.0014 |

Format and cell explain **R^2 = 0.9989** of log input length (variance inflation 901; leftover SD 0.0339 on the log scale). Within a table, length is almost a relabelling of format, so this model cannot say which of the two matters. The "length + format" slope is estimated only from that leftover, i.e. from small table-to-table differences in how much longer each format is, so its sign and size should not be interpreted despite its p-value. The length-only slope is **negative** (-0.195): within a table, the longer prompts are the ones with fewer output tokens. That is the format effect seen through length (CSV is shortest and longest-answering), not evidence that length lowers output.

## S. Across table sizes, format held fixed

**Size elasticity: 0.152** (95% CI [0.114, 0.191], p < 0.0001). Within the same format and task, output grows by about 0.15% for each 1% longer input. Table size (80 vs 400 rows) accounts for 96.6% of this within-format length variation.

If output followed input length at this rate, a longer prompt would give more output, so CSV, the shortest, should produce the **fewest** tokens. The table compares the observed gap with that prediction.

| Format | Input vs CSV | Observed change vs CSV | Predicted from length alone | Length-adjusted change vs CSV | Adjusted p |
| --- | --- | --- | --- | --- | --- |
| json | 1.80x | -14.2% [-16.9, -11.5] | +9.4% | -21.6% [-24.8, -18.3] | <0.0001 |
| xml | 2.75x | -16.6% [-19.5, -13.5] | +16.7% | -28.5% [-31.9, -24.9] | <0.0001 |
| txt | 1.94x | -16.4% [-19.0, -13.7] | +10.6% | -24.4% [-27.7, -21.1] | <0.0001 |

"Observed" is the format effect without the length term (point estimates equal Model 1A: json -14.2%, xml -16.6%, txt -16.4%). "Predicted from length alone" is elasticity x log input ratio. "Length-adjusted" is the format effect with the length term in the model.

### S2. Is the slope the same for every format?

H0: one common slope. F(3, 35) = 1.92, p = 0.1450: Fail to reject H0.

| Format | Size elasticity | 95% CI |
| --- | --- | --- |
| csv | 0.183 | [0.134, 0.233] |
| json | 0.143 | [0.103, 0.183] |
| xml | 0.142 | [0.096, 0.188] |
| txt | 0.143 | [0.104, 0.182] |

## Interpretation

- **Input length does not explain the CSV gap; it points the other way.** Across table sizes, longer inputs bring more output (elasticity 0.15). CSV is the shortest prompt, so length alone predicts CSV should give the fewest output tokens, yet it gives the most.
- After adjusting for length, the gap vs CSV is **larger**, not smaller: json -21.6%, xml -28.5%, txt -24.4% (3/3 significant). CSV's extra output looks like a property of the format, not of its length.
- Within a single table, length and format cannot be separated (W), so this argument depends on the across-size slope carrying over to format-driven length differences. That is an assumption, not a result.

## Caveats

- **The size elasticity is not a pure prompt-length effect.** A 400-row table is longer and also has more records to scan, so the slope mixes "more text" with "harder search". It describes how output scales across the table sizes tested, not what would happen if a CSV prompt were padded to JSON length.
- Only two table sizes, so the slope comes from essentially one contrast (80 vs 400 rows); linearity in log length is assumed, not checked.
- A clean test needs input length varied with format held fixed (padding, or whitespace-only changes). That needs new API runs.
- Exploratory and post-collection; 36 clusters; output tokens include reasoning tokens.

## Files

- Script: `analysis/regression_models/input_length_regression.py`. Run from the repository root: `uv run --locked python -m analysis.regression_models.input_length_regression`
- `results.json`: every number above.
