# Publish the project to GitHub

Repository: https://github.com/suyashgarje02/indian-ecommerce-eda

The repository was verified as public. The connected GitHub integration in this session could read the repository but did not have API content-write access. Use Git from Colab or a local terminal to publish the bundle.

## 1. Create a fine-grained token

Create a fine-grained personal access token limited to `suyashgarje02/indian-ecommerce-eda` with **Contents: Read and write** permission. Do not paste the token into chat, notebook source, or a committed file.

In Colab, open the Secrets panel (key icon), create a secret named `GITHUB_TOKEN`, and enable notebook access.

## 2. Upload and extract the final bundle

Download `indian_ecommerce_final_submission.zip` from this conversation and upload it to Colab. Then run:

```python
!unzip -q -o /content/indian_ecommerce_final_submission.zip -d /content/
```

The prepared project root will be `/content/indian_ecommerce_submission`.

## 3. Push the bundle without saving the token in Git config

```python
from google.colab import userdata
from pathlib import Path
import shutil, subprocess, os, base64

TOKEN = userdata.get('GITHUB_TOKEN')
USERNAME = 'suyashgarje02'
REPO_URL = 'https://github.com/suyashgarje02/indian-ecommerce-eda.git'
BUNDLE = Path('/content/indian_ecommerce_submission')
REPO_DIR = Path('/content/indian-ecommerce-eda')

if not REPO_DIR.exists():
    subprocess.run(['git', 'clone', REPO_URL, str(REPO_DIR)], check=True)

# Copy only prepared source, documentation, reports and visualizations.
for name in ['README.md', '.gitignore', 'requirements.txt', 'GITHUB_PUSH_GUIDE.md',
             'notebooks', 'scripts', 'reports', 'visualizations']:
    src = BUNDLE / name
    dst = REPO_DIR / name
    if src.is_dir():
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    elif src.exists():
        shutil.copy2(src, dst)

# Safety check: never push raw/analysis-ready transaction CSVs.
for p in list(REPO_DIR.rglob('*.csv')):
    if p.parent.name in {'raw', 'processed'} or 'analysis-ready' in p.name or 'transactions-cleaned' in p.name:
        p.unlink()

subprocess.run(['git', '-C', str(REPO_DIR), 'config', 'user.name', 'Suyash Garje'], check=True)
subprocess.run(['git', '-C', str(REPO_DIR), 'config', 'user.email', 'YOUR_GITHUB_NOREPLY_EMAIL'], check=True)  # replace with the noreply address shown in GitHub settings
subprocess.run(['git', '-C', str(REPO_DIR), 'add', '.'], check=True)
subprocess.run(['git', '-C', str(REPO_DIR), 'status', '--short'], check=True)
subprocess.run(['git', '-C', str(REPO_DIR), 'commit', '-m', 'Add e-commerce EDA capstone deliverables'], check=False)

# Supply the credential only to this git process via a temporary HTTP header.
basic = base64.b64encode(f'{USERNAME}:{TOKEN}'.encode()).decode()
env = os.environ.copy()
env['GIT_CONFIG_COUNT'] = '1'
env['GIT_CONFIG_KEY_0'] = 'http.extraheader'
env['GIT_CONFIG_VALUE_0'] = f'AUTHORIZATION: basic {basic}'
subprocess.run(['git', '-C', str(REPO_DIR), 'push', 'origin', 'main'], env=env, check=True)

# Clear notebook variables containing the token.
del TOKEN, basic
env.pop('GIT_CONFIG_VALUE_0', None)
print('Push completed. Verify the repository tree in your browser.')
```

If Git says the remote branch has commits, pull/rebase and inspect the changes before pushing. Do not force-push. Check the `git status` list and confirm no transaction-level CSV appears before committing.

## 4. Final repository structure

```text
indian-ecommerce-eda/
├── README.md
├── .gitignore
├── requirements.txt
├── GITHUB_PUSH_GUIDE.md
├── notebooks/capstone-eda.ipynb
├── scripts/data_cleaning.py
├── reports/
│   ├── data-cleaning-report.pdf
│   ├── eda-report.pdf
│   ├── executive-summary.pdf
│   ├── final_eda_*.csv
│   └── final_analysis_metrics.json
└── visualizations/*.png
```

Never upload the raw 491 MB CSV or the analysis-ready transaction-level CSV.
