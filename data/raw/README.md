# Raw OULAD data (local extracted CSVs)

Download the official 44.6 MB archive from the [UCI OULAD record](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset) and save it as `data/oulad.zip`. Extract the seven source CSVs into this directory with:

```bash
python scripts/extract_oulad.py --zip data/oulad.zip --out data/raw
```

The extractor writes only the seven expected CSV basenames and will not overwrite existing source files unless `--overwrite` is explicitly provided. Do not edit the original CSVs. EDU-CLEAN validates their schemas and records SHA-256 hashes before and after each run.

The compressed archive may be committed to the GitHub repository if required by the assignment (44.6 MB, below GitHub's 100 MiB regular-Git hard limit, though command-line upload is required above the 25 MiB browser limit). The extracted `studentVle.csv` is 432.8 MB and must not be committed to ordinary Git; local extracted files are ignored by `.gitignore`.

OULAD is listed by UCI under CC BY 4.0. Preserve this attribution:

Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2015). *Open University Learning Analytics dataset* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5KK69
