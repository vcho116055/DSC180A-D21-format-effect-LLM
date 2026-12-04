# Evaluating Input Format Effects on Evidence Following in Large Language Models

DSC 180A (section D21) Quarter 1 project by Xiao Cheng and Vincent Cho, mentored by Armin Schwartzman.

We asked GPT-5.6 Luna (medium reasoning) to look up values in tables written as CSV, JSON, XML, or labeled plain text, and compared how often its answers were correct and how many tokens it used. The main study had 36 sampled tables, three tasks (direct lookup, attribute selection, two-table retrieval) and 5,184 primary requests. Findings:

- **Accuracy** was 98.5% and did not differ detectably between formats in any task.
- **Output tokens:** CSV led the model to write 18–22% more output tokens, including hidden reasoning, than the other formats.
- **Altered values:** none of the answers on altered tables fell back to the original value.
- **File uploads:** uploading a table as a file instead of pasting it lowered accuracy, almost entirely through CSV uploads.

The report (submitted on Gradescope) describes the methods and results. This README explains how to reproduce them.

## Reproduce the report's results (no API key, no datasets)

Every hypothesis test, regression, and table in the report can be recomputed on a fresh clone from the aggregate results committed to this repository. These commands make **no API calls** and need **no source datasets**. They take a few minutes in total.

### 1. Install the environment

The project uses Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs the exact package versions recorded in `uv.lock`.

```sh
# Install uv if needed
#   macOS/Linux:  curl -LsSf https://astral.sh/uv/install.sh | sh
#   Windows:      powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

git clone https://github.com/vcho116055/DSC180A-D21-format-effect-LLM.git
cd DSC180A-D21-format-effect-LLM
uv python install 3.12.14
uv sync --locked
```

`.python-version` pins Python 3.12.14. If your uv version cannot download 3.12.14, run `uv self update`, or use any 3.12 release by adding `--python 3.12` to the `uv sync` and `uv run` commands below. The dependencies are pinned in `pyproject.toml` and locked in `uv.lock`: numpy, pandas, matplotlib, statsmodels/scipy, and the OpenAI SDK, which is used only for data collection.

### 2. Run the unit tests

```sh
uv run --locked python -m unittest analysis.attribute_selection_tests.test_classical_tests analysis.direct_lookup_tests.test_direct_format_tests analysis.two_table_join_tests.test_join_format_tests analysis.file_vs_inline_tests.test_file_vs_inline_tests analysis.november_token_tests.test_november_token_tests analysis.regression_models.test_common analysis.regression_models.test_models analysis.round2_format_tests.test_stat_tests
```

All 50 tests should pass.

### 3. Recompute the results

Run these from the repository root. Each script writes only to its own `analysis/<folder>/results/` and prints a summary.

```sh
uv run --locked python -m analysis.direct_lookup_tests.direct_format_tests
uv run --locked python -m analysis.attribute_selection_tests.attribute_format_tests
uv run --locked python -m analysis.two_table_join_tests.join_format_tests
uv run --locked python -m analysis.file_vs_inline_tests.file_vs_inline_tests
uv run --locked python -m analysis.november_token_tests.november_token_tests
uv run --locked python -m analysis.regression_models.token_format_regression
uv run --locked python -m analysis.regression_models.input_length_regression
uv run --locked python -m analysis.regression_models.file_inline_regression
uv run --locked python -m analysis.regression_models.round2_call_regression
uv run --locked python -m analysis.round2_format_tests.round2_format_tests
```

The permutation tests use fixed seeds, so a fresh run reproduces the committed `results/` files. Only the regression outputs differ, and only in the last decimal places of floating-point values.

### Where each result in the report comes from

| Report section | Result | Source |
| --- | --- | --- |
| 3.1 Accuracy by task and format | Accuracy counts, bootstrap intervals vs. CSV | `results/november_replication/` (`README.md`, `REPORT.md`, `summary_task_format.csv`, `analysis.json`) |
| 3.1, Table A1 | Permutation F, Friedman, and classical F tests; pairwise Holm tests | `analysis/direct_lookup_tests/`, `analysis/attribute_selection_tests/`, `analysis/two_table_join_tests/` (`results/results.json`) |
| 3.2, Figures A1–A2 | Repeat consistency; present vs. absent errors | `results/november_replication/repeat_consistency.png`, `present_vs_absent.png`, `primary_repeat_by_task.csv` |
| 3.3, Table A2 | File vs. inline sign-flip tests (pooled and per format, strict and tolerant) | `analysis/file_vs_inline_tests/results/results.json` |
| 3.3 | Numeric-precision sensitivity | `results/november_replication/file_precision_sensitivity.json` |
| 3.4, Table 1, Table A3 | Output tokens by format; permutation and Holm tests | `analysis/november_token_tests/results/results.json` |
| 3.4, Table A3 caption | Log output-token regression (14.2%, 16.6%, 16.4%) | `analysis/regression_models/results/token_format_regression/` |
| 3.4 | Input-length ratios (1.80, 1.94, 2.75) and length-adjusted gap | `analysis/regression_models/results/input_length_regression/` |
| 3.5 | Realistic-edit, 800-row, and synthetic checks | `results/november_replication/summary_stage.csv`, `REPORT.md` |

Every folder under `analysis/` has its own README and `SUMMARY.md`, which explain the test and give the full numbers. See [analysis/README.md](analysis/README.md) for the conventions they share.

## Data

### What is in this repository

The repository contains **aggregate results only**:

- per-table counts and means;
- summary CSVs and JSON files;
- plots;
- SHA-256 hashes of the source files;
- provenance records.

The per-table aggregates used by the tests are in `analysis/november_exports/` and `results/november_replication/`. They are enough to rerun every analysis above.

### What is not, and why

Prompts and raw model responses embed rows of the source datasets. The provenance and redistribution terms of those datasets have not been verified, so the following stay on the team's machines and are ignored by Git:

- the source CSVs;
- generated cases;
- prompts;
- raw responses.

The withheld files and their hashes are listed in [results/TRANSFER_REVIEW.md](results/TRANSFER_REVIEW.md) and [results/withheld_artifacts.json](results/withheld_artifacts.json).

### Getting the source datasets (only needed to collect new data)

All of these are public Kaggle datasets. Save them under `data/`, which Git ignores:

| File | Dataset | Used for |
| --- | --- | --- |
| `data/titanic.csv` | Titanic (transformed version with 1,309 rows; first 891 used) | Primary study |
| `data/redwine.csv` | Red Wine Quality (1,599 rows) | Primary study |
| `data/medicalcost.csv` | Medical Cost Personal Datasets (1,338 rows) | Primary study |
| `data/IBM.csv` | IBM HR Analytics Employee Attrition (1,470 rows) | Supplementary direct lookup |
| `data/avocado.csv` | Avocado Prices (18,249 rows) | Supplementary direct lookup |
| `data/creditcard.csv` | Credit Card Fraud Detection (284,807 rows) | Supplementary direct lookup |

Different downloads of the "same" dataset can differ in rows, columns, or order. To reproduce our exact tables, check your file's SHA-256 against the hash recorded in `results/november_replication/provenance.json`, the run manifests, or [data/README.md](data/README.md). That README also documents the expected columns and row assumptions.

## Collecting new data (paid API calls)

Collecting new data is **not needed** to reproduce the report. To run a new study:

1. Copy `.env.example` to `.env`.
2. Set your own `OPENAI_API_KEY` in `.env`. Never commit `.env`.
3. Place the datasets above in `data/`.
4. Follow [experiments/README.md](experiments/README.md).

Each study has a frozen protocol, a hard spending cap, and a `run` action that is the only command that sends model requests. Always use a new output directory, and never overwrite a completed run. The November study's runner is `experiments/overall_replication_v2.py`, with its protocol in `experiments/overall_replication_v2_protocol.md`.

The November study used these settings:

- medium reasoning, no tools, and no conversation history;
- `store=False`;
- 4,096 maximum output tokens;
- no retries;
- a 180-second timeout;
- 12 concurrent requests;
- a $50 cap. The accounted spend was $27.48.

## Repository structure

```text
README.md                  # this file: how to reproduce the report
pyproject.toml, uv.lock    # pinned Python 3.12 environment (uv)
.python-version            # Python 3.12.14
.env.example               # blank API credential template (copy to .env, never commit)
analysis/                  # offline hypothesis tests and regressions behind the report (start here)
  direct_lookup_tests/  attribute_selection_tests/  two_table_join_tests/
  file_vs_inline_tests/  november_token_tests/  regression_models/
  round2_format_tests/  november_exports/      # per-table aggregates used by the tests
experiments/               # data-collection code, frozen protocols, offline unit tests
results/
  november_replication/    # published aggregates, report, and plots from the main study
  week4_*/  round2_newdata/  luna_pilot_*/      # earlier rounds (aggregates only)
methodology/               # write-ups of all four study rounds and their limitations
data/README.md             # dataset schema, assumptions, and hashes (data files themselves are local only)
docs/                      # design proposals and notes on the original pilot and environment
exploratory_luna.py        # original counting pilot (Round 1), kept for the record
results_overview.ipynb     # charts of the earlier (pre-November) studies
AI_USE.md                  # how AI tools were used
```

## Earlier rounds

The main study (November 3–4) followed four earlier rounds:

1. a counting pilot on Titanic;
2. a direct-lookup study;
3. a knowledge follow-up;
4. selection and join experiments.

[methodology/README.md](methodology/README.md) documents all four rounds. The original pilot setup and environment notes, which were previously this README, are in [docs/pilot_and_environment_notes.md](docs/pilot_and_environment_notes.md).

## AI use

The research question and experimental design came from the project members. Parts of the code were generated with Claude Code and reviewed by the team. See [AI_USE.md](AI_USE.md).
