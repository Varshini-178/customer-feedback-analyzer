# Interview guide

## 30-second pitch

"I built a Flask web app that analyzes customer reviews with three pretrained Hugging Face models: one for sentiment, one for a 1-5 star rating and one for emotion with an emoji. You can analyze a single review or upload a CSV, see the results in a table, and download them as CSV or JSON. I designed it to run on an 8 GB laptop by loading one model at a time, and I validated every input and wrote automated tests."

## 2-minute walkthrough

1. **Problem:** too many reviews to read by hand.
2. **Flow:** the browser sends a review or a CSV to Flask; validators reject bad input; `feedback_service` runs the three models; results go to an in-memory history and are rendered with Jinja2 templates; export routes create CSV/JSON from the real results.
3. **Models:** three pretrained models, because sentiment, rating and emotion are different tasks.
4. **Engineering choices:** lazy model loading, one model in RAM at a time, batching sorted by length, CSRF tokens, escaped output, no uploads written to disk, limits on size/rows/characters.
5. **Honesty about limits:** models were trained on tweets/product reviews; scores are probabilities, not accuracy; history is in memory only.

## Demo script (3 minutes)

1. Show the dashboard (empty state).
2. Analyze a clearly positive review, then a negative one; explain the three results and the "How to read these numbers" box.
3. Analyze a mixed review (e.g. "Love the phone but delivery was a nightmare") and explain why the models may disagree.
4. Upload `sample_with_issues.csv`: show analysed rows, rejected rows with reasons, then download the CSV and JSON.
5. Show the History page and say it resets on restart.
6. In VS Code, run `pytest` and show the passing tests.

## Likely questions and good answers

**Why three models instead of one?**
They answer different questions. Sentiment is polarity (3 classes), rating is an ordinal 1-5 estimate, emotion is the specific feeling (6 classes). One model cannot give all three, and I can show where they disagree.

**What is the difference between sentiment and emotion?**
Sentiment is overall direction: positive, neutral or negative. Emotion is the specific feeling. Anger and sadness are both negative sentiment but need different responses.

**Why might sentiment and rating disagree?**
Different training data (tweets vs product reviews), different label sets (3 vs 5 classes), and ambiguous text such as "great phone, awful delivery".

**What does the "confidence" number mean?**
It is the softmax probability of the chosen label: how strongly the model prefers it over the others. It does not measure correctness; models can be confidently wrong.

**How did you handle limited RAM?**
Models load lazily. In the default `low` mode I load model 1, run all texts through it, free it, then do model 2 and 3, so only one is in memory. A `keep` mode trades RAM for speed. I also use `torch.inference_mode()`, small batches and dynamic padding.

**How does batching help without changing results?**
I sort texts by length so short reviews are not padded to the length of a long one, and process them in small batches. Each review is still scored from its own tokens, so predictions are unchanged. A live test checks that batch results equal one-by-one results.

**Why is each model loaded once rather than per request?**
Loading reads hundreds of MB from disk and takes seconds. With `keep` mode it is done once; with `low` mode I deliberately pay that cost to save RAM.

**How did you validate CSV uploads?**
Extension check, size limit enforced by Flask (413), binary/encoding check (UTF-8 then Windows-1252), pandas parsing with strict bad-line handling and a row cap, required column check, then per-row validation. Bad rows are reported with row number and reason instead of being dropped silently. The file is never saved or executed.

**What security measures did you add?**
Secret key from environment, CSRF tokens on every POST, Jinja auto-escaping (no `|safe`) against XSS, a Content-Security-Policy and other headers, no stack traces shown to users, input limits, and formula neutralisation in CSV exports against "CSV injection".

**Why no database?**
The requirement was simple recent history. An in-memory, per-session store is enough and avoids storing customer text. The trade-off is that it disappears on restart. A database would be the next step for persistence.

**Why is history per session instead of global?**
So visitors do not see each other's reviews. A signed cookie holds a random id; the server keeps a bounded dictionary of recent results per id.

**How do you know your tests are meaningful?**
Unit tests cover validators, CSV parsing, label mapping and the memory strategy. Route tests use a stand-in service so they are fast. Live tests run the real models on clearly positive/negative reviews and check label validity and batch consistency. I am clear about which tests cover which layer.

**What are the limitations?**
Trained mostly on tweets or product reviews, English focus for two models, no neutral emotion class, estimates not facts, CPU speed, history lost on restart, and no handling of sarcasm.

**How would you improve it?**
Fine-tune on in-domain reviews, add a neutral/other emotion option, aspect-based analysis (delivery vs product), a database for persistence, a background job queue for big CSVs, and a hosted deployment with enough RAM.

**How would you deploy it?**
Use a production WSGI server instead of Flask's development server, set `SECRET_KEY` and HTTPS cookie settings, and choose hosting with enough memory for the models (free tiers are often too small). I would verify this against the provider's current limits before promising it.

## Things to be able to say honestly

- Which parts you wrote or understood yourself, and what you learned from running the code.
- That predictions come from pretrained models you did not train.
- That deployment (if not done) is future work.
