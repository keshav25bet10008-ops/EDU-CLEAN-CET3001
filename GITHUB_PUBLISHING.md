# Publish EDU-CLEAN-CET3001 on GitHub (Windows PowerShell)

This release package is prepared for a **public** GitHub repository named `EDU-CLEAN-CET3001`.

## 1. Create an empty public repository

1. Sign in to GitHub and open <https://github.com/new>.
2. Repository name: `EDU-CLEAN-CET3001`.
3. Select **Public**.
4. Leave **Add a README**, **Add .gitignore**, and **Choose a license** unchecked. The project already contains these files.
5. Click **Create repository** and keep the page open.

## 2. Extract the prepared ZIP

1. Download `EDU-CLEAN-CET3001-publication.zip`.
2. Extract it. You should get a folder named `EDU-CLEAN-CET3001`.
3. Open that folder in File Explorer.
4. Click the address bar, type `powershell`, and press Enter. PowerShell will open in that folder.

## 3. Check Git and initialise the repository

Check Git is installed:

```powershell
git --version
```

If PowerShell says Git is not recognised, install Git for Windows from <https://git-scm.com/download/win>, then reopen PowerShell.

Initialise the local repository and stage the files:

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
```

**Important safety check before committing:**

- `data/oulad.zip` should be staged (the original compressed archive is approximately 46 MB and is below GitHub's 100 MiB single-file Git limit).
- The extracted files under `data/raw/` must NOT be staged. The 430+ MB `studentVle.csv` is intentionally excluded by `.gitignore`.
- No file named `outlier_detection_results.csv` or other row-level derived student export should be staged.

If a file under `data/raw/` appears in `git status`, stop and inspect `.gitignore` before continuing. Do not use `git add -f` on raw data.

## 4. Commit and push

Copy the repository URL from the empty GitHub repository page. It will look like:

`https://github.com/YOUR_GITHUB_USERNAME/EDU-CLEAN-CET3001.git`

Replace the placeholder with your actual GitHub username or organisation, then run:

```powershell
git commit -m "Initial release: EDU-CLEAN real OULAD experiments"
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/EDU-CLEAN-CET3001.git
git push -u origin main
```

GitHub will prompt you to authenticate in the browser or through its configured credential manager. Never paste a password or personal access token into this project or README.

If Git asks you to configure your identity, use the name and verified email associated with your GitHub account:

```powershell
git config --global user.name "Keshav Hardainiya"
git config --global user.email "YOUR_VERIFIED_GITHUB_EMAIL"
```

Then repeat the commit and push commands.

## 5. Create a version tag

After the main branch is visible on GitHub:

```powershell
git tag -a v1.0.0-real-data -m "Verified real OULAD Milestone 2 results"
git push origin v1.0.0-real-data
```

## 6. Verify the public repository

Open:

`https://github.com/YOUR_GITHUB_USERNAME/EDU-CLEAN-CET3001`

Confirm that:

- The README renders on the repository home page.
- `report/EDU_CLEAN_Practical2_Report.pdf` opens.
- Source code, tests, methodology, data attribution and aggregate results are present.
- The Actions tab shows the automated test workflow.
- `data/raw/` does not contain uploaded extracted CSVs.

## 7. Google Classroom submission PDF

After the repository is public, copy its exact URL from the browser and provide it to the project team. The separate one-page Google Classroom submission PDF should contain that real URL (and a clickable link/QR code). Do not submit a placeholder URL.

## Data publication policy

The compressed OULAD archive is redistributed with attribution under the dataset's CC BY 4.0 terms. Extracted raw files and row-level derived student data are not committed. The public academic report masks the registration number; the full report should be used only for private institutional submission.
