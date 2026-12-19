# Synthetic Market

Desktop app that simulates how synthetic customers respond to a product:
ACCEPT / REJECT / CONDITIONAL, purchase interest (0–100), reason, main concern,
suggestion and feedback. Works fully offline with the built-in **Mock** provider.

## Install and run

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m synthetic_market         # desktop app
```

No API key is needed. Without one, the Mock provider is used.

## Optional: Gemini

Either set an environment variable or paste the key in *Settings*:

```bash
export GEMINI_API_KEY=your-key     # PowerShell: $env:GEMINI_API_KEY="your-key"
```

Keys are never committed, printed in full, or logged. A saved key lives in
`~/.synthetic_market/settings.json` with owner-only permissions. The app does
not read `.env` files; see `.env.example`.

## Command line

```bash
python -m synthetic_market.cli demo                          # sample product + price experiment
python -m synthetic_market.cli status                        # database and key status
python -m synthetic_market.cli populate --name "City A" --size 200 --seed 7
python -m synthetic_market.cli product add --name "Eco Bottle" --price 19.99 --quality 80
python -m synthetic_market.cli product list
python -m synthetic_market.cli simulate PRODUCT_ID POPULATION_ID --provider mock
python -m synthetic_market.cli experiment PRODUCT_ID POPULATION_ID --prices 12,15,18
python -m synthetic_market.cli results SIMULATION_ID --export results.csv
python -m synthetic_market.cli history
```

Use `--db path/to/file.db` to work with a separate database.

## Tests

```bash
pip install -r requirements.txt
python -m compileall -q synthetic_market tests
pytest
```

Tests use temporary in-memory or on-disk databases, make no network calls, and
need no API key. GUI tests run headless.

## Project layout

```
synthetic_market/
  config.py      settings, data paths, key resolution
  models.py      Pydantic models and validation
  population.py  seeded customer generation
  providers.py   Gemini REST client, Mock provider, error types
  engine.py      batch simulations, retries, cancel, price experiments
  database.py    SQLite schema, migration, parameterised queries
  analytics.py   pandas summaries, segmentation, CSV export
  services.py    shared app context (database, settings, running jobs)
  cli.py         command-line interface
  gui/           PySide6 pages, theme, background worker
tests/           pytest suite
```

## Behaviour guarantees

- Price experiments reuse the same customers for every price.
- Each evaluation is saved as it completes; failed customers are recorded
  with their error and successful results are kept.
- Retries apply to rate limits, timeouts and malformed AI output. Auth errors
  stop the run at once.
- Only one background job runs at a time, so a double-click cannot start a
  duplicate run.
- Opening an older database upgrades it in place; no data is dropped.
- Simulations store a product snapshot, so history stays accurate after a
  product is edited or deleted.

## Limitations

- The Gemini path is covered by tests using a mocked HTTP session. It has not
  been run against the live API in this environment.
- Gemini makes one request per customer and does not cache results, so large
  populations use API quota.
- The "revenue index" (price × acceptance) is a heuristic, not a forecast.
- Small segments give unstable percentages.
- Closing the window waits for the running job to stop, which can take up to
  one request timeout (60 s by default).
