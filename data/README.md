# Dataset

The repository includes the official compressed OULAD archive at `data/oulad.zip`.

Dataset record: https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset  
Dataset DOI: https://doi.org/10.24432/C5KK69  
Dataset licence: Creative Commons Attribution 4.0 International (CC BY 4.0).

Extract the seven source CSVs locally:

```bash
python scripts/extract_oulad.py --zip data/oulad.zip --out data/raw
```

The extracted `data/raw/*.csv` files are ignored by Git because the large `studentVle.csv` file is over 430 MB. The compressed ZIP is included. Preserve the attribution when redistributing the dataset.
