# Reproducing the EDU-CLEAN analysis

This guide describes the environment and commands used to reproduce the published OULAD analysis.

## Source repository

```bash
git clone https://github.com/keshav25bet10008-ops/EDU-CLEAN-CET3001.git
cd EDU-CLEAN-CET3001
```

## Requirements

- Python 3.10 or later (the published run used Python 3.13)
- Sufficient disk space for the extracted OULAD archive; `studentVle.csv` is over 430 MB
- The Python packages listed in `requirements.txt`

## Create the environment

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Extract the source dataset

The original compressed OULAD archive is stored at `data/oulad.zip` under the dataset's CC BY 4.0 terms. Extract the seven expected CSV files locally:

```bash
python scripts/extract_oulad.py --zip data/oulad.zip --out data/raw
```

The extraction utility does not overwrite existing extracted files unless `--overwrite` is explicitly supplied. The extracted CSV files are ignored by Git and are not part of the public source release.

## Validate the environment

**Windows PowerShell**

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q
```

**Linux / macOS**

```bash
export PYTHONPATH=src
python -m pytest -q
```

The automated tests use synthetic fixtures. They check code paths but do not download or reproduce the full OULAD experiment.

## Run the analysis

**Windows PowerShell**

```powershell
$env:PYTHONPATH = "src"
python -m educlean.profile_missing --raw-dir data/raw
python -m educlean.run_milestone2 --raw-dir data/raw --out-dir outputs/real_oulad --fresh-run
```

**Linux / macOS**

```bash
export PYTHONPATH=src
python -m educlean.profile_missing --raw-dir data/raw
python -m educlean.run_milestone2 --raw-dir data/raw --out-dir outputs/real_oulad --fresh-run
```

The run validates the seven input schemas, records SHA-256 hashes before and after processing, preserves raw inputs, and writes the experiment tables, figures, log and manifest. The VLE table is processed in chunks (500,000 rows in the published run).

## Output interpretation

- Natural missing values and controlled masked values are tracked separately.
- MCAR and MAR are controlled masking scenarios, not diagnoses of OULAD's natural missingness mechanism.
- Submission-order donor restriction is a sensitivity proxy, not evidence of actual score-release timing.
- Injected-anomaly precision, recall and F1 apply to the chosen artificial injection design, not to all naturally unusual observations.
- Review the run manifest and experiment log alongside the generated tables.
