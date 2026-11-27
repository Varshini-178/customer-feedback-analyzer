# Customer Feedback Analyzer

Analyze customer reviews with real pretrained NLP models: **sentiment**, **star rating** and **emotion (with emoji)**. Works on a single review or on a CSV file, shows results in the browser, and exports them as CSV or JSON.

> Live demo: _not deployed yet. Add the URL here after deployment._

## Problem statement

Businesses receive far more customer reviews than anyone can read. This app reads each review with three pretrained transformer models and summarises how the customer *appears* to feel, so patterns are easier to spot. It reports **estimates**, not certainty.

## Objectives

- Analyze one review typed into a form, or many reviews from a CSV file.
- Produce three separate predictions per review: sentiment, star rating, emotion.
- Use real model inference only (no hardcoded or random results).
- Let users download results as CSV and JSON.
- Run on an ordinary 8 GB Windows laptop (CPU only).

## Features

- Dashboard with statistics counted from real results in your session
- Single-review analysis with sentiment, 1-5 star rating, emotion, emoji and a cautious plain-English explanation
- CSV upload with validation, selectable review column, rejected-row report
- Recent analysis feed (last 50, in memory) and per-session statistics
- CSV and JSON downloads
- Input limits, CSRF protection, escaped output, security headers, no uploaded file ever saved to disk
- Memory-saving model loading (one model in RAM at a time by default)
- Automated tests (pytest)

## Technologies

| Area | Tools |
|---|---|
| Backend | Python, Flask |
| NLP | Hugging Face Transformers, PyTorch (CPU) |
| Data | Pandas, CSV, JSON |
| Frontend | HTML5, CSS3, a little vanilla JavaScript |
| Testing | Pytest |

## Architecture

```
Browser ──form / CSV upload──▶ Flask routes ──▶ validators (utils/validators.py, csv_handler.py)
                                   │
                                   ▼
                         feedback_service  (runs the three models one after another)
                          ├─ sentiment_service  ─ cardiffnlp/twitter-roberta-base-sentiment-latest
                          ├─ rating_service     ─ nlptown/bert-base-multilingual-uncased-sentiment
                          └─ emotion_service    ─ bhadresh-savani/distilbert-base-uncased-emotion
                                   │
                                   ▼
        history_store (in memory, per browser session)  ──▶  Jinja templates / CSV & JSON export
```

Each model is loaded only when needed and (in the default `low` memory mode) released right after use, so only one model occupies RAM at any time.

## Folder structure

```
customer-feedback-analyzer/
├── app.py                  # creates the Flask app, error handlers, entry point
├── config.py               # settings (limits, model ids, memory mode) from environment
├── requirements.txt
├── .env.example            # copy to .env (never commit .env)
├── pytest.ini
├── routes/                 # main_routes (pages), analysis_routes (single + CSV), export_routes
├── services/               # base_model (shared loader), sentiment/rating/emotion services,
│                           # feedback_service (combines them), history_store (in-memory feed)
├── utils/                  # validators, csv_handler, emoji_mapper, security (CSRF + headers)
├── templates/              # base, index, analyze, bulk_analysis, results, history, error, _macros
├── static/css, static/js   # style.css, app.js
├── scripts/setup_models.py # check sizes, download and verify models, run a demo
├── sample_data/            # sample_feedback.csv, sample_with_issues.csv
└── tests/                  # validators, csv_handler, services, routes, live-model tests
```

There is no `uploads/` folder on purpose: uploaded CSV files are parsed in memory and never written to disk, so there is nothing to clean up or leak.

## Installation (Windows, VS Code)

Full beginner walkthrough: see **[SETUP_WINDOWS.md](SETUP_WINDOWS.md)**. The short version, in the VS Code terminal, inside the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python scripts/setup_models.py sizes      # see download sizes first
python scripts/setup_models.py download   # one-time model download
```

Requirements: Python 3.10-3.13 (Python 3.12 is the fallback if a package has no wheel for your version), about 5 GB free disk, and 8 GB RAM recommended.

## Run

```powershell
python app.py
```

Open <http://127.0.0.1:5000>. Stop with `Ctrl + C`.

## Sample CSV format

```csv
feedback
"The delivery was fast and the packaging was perfect."
"Stopped working after two days. Very disappointed."
```

- UTF-8 recommended (Windows Excel's default encoding is also accepted)
- Header row required; default column is `feedback` (case-insensitive) or type another name in the upload form
- Up to **500 rows**, **2 MB**, and **1000 characters** per review (all configurable in `.env`)
- Blank or invalid rows are listed as rejected with a row number and reason

Samples: `sample_data/sample_feedback.csv` (clean) and `sample_data/sample_with_issues.csv` (blank and invalid rows).

## Using the app

1. **Single review:** open *Single review*, paste text, click *Analyze review*.
2. **Bulk:** open *Bulk CSV*, choose a file, click *Upload and analyze*. Large files take minutes on a CPU.
3. **Download:** use the CSV / JSON buttons on the result pages or the History page.
4. **History:** shows the last 50 analyses of your browser session. It is stored in memory and disappears when the app restarts.

## Testing

```powershell
pytest                                   # fast tests, no model download needed
set RUN_MODEL_TESTS=1                    # Command Prompt   (PowerShell: $env:RUN_MODEL_TESTS="1")
pytest tests/test_models_live.py -v -s   # tests with the real models
```

The route tests use a clearly labelled stand-in service so they run in seconds; the live tests exercise the real models.

## Model details and limitations

| Task | Model | Labels | License | Notes |
|---|---|---|---|---|
| Sentiment | `cardiffnlp/twitter-roberta-base-sentiment-latest` | negative, neutral, positive | CC BY 4.0 | English; trained on ~124M tweets and fine-tuned on TweetEval |
| Star rating | `nlptown/bert-base-multilingual-uncased-sentiment` | 1 to 5 stars | MIT | Product reviews in 6 languages; model card reports ~67% exact / ~95% within one star on English |
| Emotion | `bhadresh-savani/distilbert-base-uncased-emotion` | sadness, joy, love, anger, fear, surprise | Apache-2.0 | Trained on dair-ai/emotion (English tweets); **no neutral class** |

Label sources: the models' Hugging Face model cards. The app reads the real labels from each model's configuration at load time and refuses to run if they are not the expected ones.

Limitations to be honest about:

- **Domain mismatch:** the sentiment and emotion models learned from tweets; long, formal reviews can be less reliable.
- **Models can disagree.** Sentiment (3 classes), rating (5 classes) and emotion (6 classes) answer different questions and were trained on different data.
- **"Confidence" is a softmax probability:** it shows how strongly a model prefers its label, not the chance that it is right.
- **Emotion has no neutral option**, so factual text still receives an emotion.
- **English focus:** sentiment and emotion models are English only.
- **Long text is truncated** (default 384 tokens); reviews are capped at 1000 characters anyway.
- **History is temporary** (in memory), per browser session, and shared by nobody.
- **Not a decision-making tool:** do not use these outputs alone to judge a customer or employee.

## Configuration

See `.env.example`. Key settings: `SECRET_KEY`, `MAX_REVIEW_CHARS`, `MAX_UPLOAD_MB`, `MAX_CSV_ROWS`, `MODEL_MEMORY_MODE` (`low` or `keep`), `BATCH_SIZE`, `MAX_TOKENS`, `HF_HOME` (where models are stored).

## Security notes

- Secrets live in `.env` (ignored by Git); `SECRET_KEY` is read from the environment.
- Output is escaped by Jinja2 (no `|safe`), CSRF tokens protect every POST, and a Content-Security-Policy forbids inline scripts.
- Uploads are size-limited, extension-checked, decoded and parsed as text only, never saved or executed.
- CSV downloads neutralise spreadsheet formulas (a review starting with `=` is prefixed with `'`).
- Error pages never show stack traces; details go to the terminal log.
- Customer reviews can contain personal data: do not upload real customer data to a shared deployment unless you have the right to, and remember anything analysed stays in server memory until restart.

## Screenshots

### Home dashboard
![Home dashboard](docs/screenshots/home.png)

### Single review analysis
![Single review result](docs/screenshots/single-result.png)

### Bulk CSV analysis
![Bulk results](docs/screenshots/bulk-results.png)

## Author

- Name: V.Varshini
- Email / LinkedIn / GitHub: varshinibabu178@gmail.com,linkedin.com/in/varshini-v-ai/, github.com/varshini-178

