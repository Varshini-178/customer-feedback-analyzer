# Windows + VS Code setup guide (step by step)

Every command below goes in the **VS Code terminal** (menu *Terminal → New Terminal*, or `Ctrl + `` ` ``) unless it says otherwise. Run them in order. After each step, check the "You should see" line before continuing.

"Compile" note: Python does not need compiling. You *run* it. Running = typing `python app.py` in the terminal.

---

## Step 1: Unzip and open the project

1. Right-click the zip → **Extract All…** → pick a folder such as `D:\Projects` (not inside the zip window).
2. VS Code → **File → Open Folder…** → choose the `customer-feedback-analyzer` folder → *Yes, I trust the authors*.
3. Open the terminal. The path shown should end with `customer-feedback-analyzer`.

**You should see:** `app.py`, `config.py`, `requirements.txt` in the left file list.

## Step 2: Check disk space (you need about 5 GB free)

```powershell
Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{n='UsedGB';e={[math]::Round($_.Used/1GB,1)}}, @{n='FreeGB';e={[math]::Round($_.Free/1GB,1)}}
```

Look at `FreeGB` for C and D. If C has less than ~5 GB free, store the models on D (see Step 6).

## Step 3: Check Python

```powershell
python --version
py -0p
```

**You should see:** `Python 3.13.x` (3.10 to 3.13 are fine for this project). If `python` is not found, reinstall Python from python.org and tick **Add python.exe to PATH**.

## Step 4: Create and activate a virtual environment

A virtual environment is a private folder of packages for this project only.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**You should see:** `(.venv)` at the start of the terminal line.

If PowerShell says *running scripts is disabled*:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

(Or open a *Command Prompt* terminal from the terminal dropdown and run `.venv\Scripts\activate.bat`.)

Tell VS Code to use it: `Ctrl + Shift + P` → **Python: Select Interpreter** → choose the one inside `.venv`.

## Step 5: Install the packages

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

This downloads PyTorch (large) and Transformers; it can take 5-15 minutes. 

**Check it worked:**

```powershell
python -c "import flask, pandas, torch, transformers; print('Flask', flask.__version__); print('pandas', pandas.__version__); print('torch', torch.__version__); print('transformers', transformers.__version__)"
```

**You should see** four version lines and no error.

If `pip install` fails:

| Error mentions | Fix |
|---|---|
| `Could not find a version that satisfies the requirement torch` | Your Python is too new for the PyTorch wheel. Install Python 3.12 from python.org, then `py -3.12 -m venv .venv` (delete the old `.venv` first) and repeat Steps 4-5 |
| `error: Microsoft Visual C++ 14.0 is required` or "building wheel failed" for `safetensors`/`tokenizers` | Same fix: use Python 3.12 so ready-made wheels are used |
| `No space left on device` | Free disk space or put the project on D: |
| Timeouts / SSL errors | Check internet/VPN, then re-run the same command (pip resumes cached files) |

## Step 6: Create your settings file

```powershell
copy .env.example .env
```

Open `.env` in VS Code and:

1. Replace `SECRET_KEY=...` with a random value. Generate one with:
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
2. If C: is short on space, remove the `#` in front of `HF_HOME=` and set it to a folder on D:, for example `HF_HOME=D:\hf_cache`. Models will then download there.
3. Leave `MODEL_MEMORY_MODE=low` (your laptop has 8 GB RAM).

## Step 7: Run the fast tests (no models needed)

```powershell
pytest
```

**You should see:** a line like `93 passed, 4 skipped`. (The 4 skipped tests use the real models; see Step 10.) If something fails, copy the last 30 lines and ask for help.

## Step 8: Check model sizes, then download the models (needs internet)

```powershell
python scripts/setup_models.py sizes
```

This asks Hugging Face for the file sizes and downloads nothing. Make sure you have that much free space, then:

```powershell
python scripts/setup_models.py download
```

**You should see**, for each of the three models, lines like `output 0: model label '...' -> app label '...'` and `loaded OK`, then `All three models are downloaded...`. The models load one at a time, so this is safe on 8 GB RAM.

Then try them on four sample reviews:

```powershell
python scripts/setup_models.py demo
```

**You should see** sentiment, stars and emotion for each review, from the real models. This also tells you how fast your laptop is.

Before you run it, close Chrome tabs and other heavy programs (check Task Manager → Performance → Memory).

## Step 9: Start the web app

```powershell
python app.py
```

**You should see:** `Running on http://127.0.0.1:5000`. Open that address in your browser.

Try:

1. **Single review:** type `The delivery was late and the box was damaged.` → *Analyze review*. The first analysis is slow (models are loaded from disk), later ones are quicker but still take several seconds in `low` memory mode.
2. **Bulk CSV:** upload `sample_data/sample_feedback.csv`.
3. Upload `sample_data/sample_with_issues.csv` to see blank rows reported as rejected.
4. Download the CSV and JSON files; check *History*.

Stop the server with `Ctrl + C` in the terminal.

**Speed vs memory:** if Task Manager shows 3 GB or more free RAM while the app runs, try `MODEL_MEMORY_MODE=keep` in `.env` (restart the app). Single reviews will then be much faster because the models stay loaded. If the laptop becomes sluggish, switch back to `low`.

## Step 10: Test with the real models (optional but recommended)

Command Prompt style:
```
set RUN_MODEL_TESTS=1
pytest tests/test_models_live.py -v -s
```
PowerShell style:
```powershell
$env:RUN_MODEL_TESTS="1"
pytest tests/test_models_live.py -v -s
```

These check a clearly positive and clearly negative review, valid label ranges, and that batching does not change predictions. If one fails, read the printed prediction first: it may be real model behaviour rather than a bug.

## Common problems

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'flask'` | The virtual environment is not active. Run `.\.venv\Scripts\Activate.ps1` |
| `Port 5000 is in use` | Run with another port: `$env:PORT="5001"; python app.py` |
| Page shows "The analysis models are unavailable" | Read the message. Usually: no internet on first run, or packages missing. Run `python scripts/setup_models.py download` |
| Laptop freezes or Python is killed | Memory is full. Close other apps, keep `MODEL_MEMORY_MODE=low`, reduce `BATCH_SIZE` to 4 in `.env` |
| Very slow on a CSV | Normal on CPU. Try 20-50 rows first. Each review runs through three models |
| Form says "form session expired" | Reload the page (the app was restarted or cookies were cleared) and resubmit |

---

# Part 2: GitHub

Do this only after the app works locally.

**Git vs GitHub:** Git is a tool on your computer that records versions of your files. GitHub is a website that stores a copy of that history online so you can share it.

## A. Pre-upload checks

```powershell
git --version
```

If it is missing: `winget install --id Git.Git -e` (or download from git-scm.com), then **close and reopen VS Code**.

Check that nothing secret or huge will be uploaded: your `.env`, `.venv` and model files are already listed in `.gitignore`.

## B. Create the repository

1. Sign up or sign in at github.com.
2. Click **+ → New repository**. Name: `customer-feedback-analyzer`. Choose **Public** (good for a portfolio; the code has no secrets) or **Private** (only you). Do **not** tick "Add a README" (we already have one). Click **Create repository**.

## C. First upload

Run in the VS Code terminal, inside the project folder (replace the name and email with yours):

```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"

git init
git status
```

`git status` must **not** list `.env`, `.venv/` or any model files. It should list `app.py`, `README.md`, etc.

```powershell
git add .
git status
git commit -m "Initial commit: Customer Feedback Analyzer"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/customer-feedback-analyzer.git
git push -u origin main
```

A browser window opens asking you to sign in to GitHub (Git Credential Manager, installed with Git for Windows). Approve it. You do not need to create or paste any password or token yourself.

**Verify:** refresh the repository page on GitHub. You should see the code and README, and you should **not** see `.env`.

## D. Everyday maintenance

```powershell
git status                          # what changed?
git add .                           # stage the changes
git commit -m "Add confidence note to result page"
git push                            # upload
```

Good commit messages say what changed and why, in the present tense ("Fix CSV header detection for BOM files"). Before every commit, read `git status`. If a secret was ever committed, change that secret immediately (removing it from history is not enough). Update the README whenever you change a feature, a limit or the setup steps.

## E. Deployment

Not done in this zip. Free hosting tiers often have much less memory than three transformer models need, so this has to be checked against the hosting provider's *current* documentation first. Ask for that as the next step once the local app works and the code is on GitHub.
