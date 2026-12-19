# Testing

## Test suite
Automated tests are in `tests/`. The project includes test modules for AI, analysis, customers, database, GUI smoke behavior, image analysis/storage, parsing, product extraction, products, repository/GUI behavior and simulation.

## Environment setup
From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If `.venv` already exists, activate it instead of recreating it.

## Run tests
```powershell
python -m pytest
python -m pytest -v
python -m pytest tests/test_simulation.py -v
```

## Test principles
- Avoid live API calls in tests where possible.
- Use the mock provider for provider-independent tests.
- Test valid, malformed and incomplete provider responses.
- Use temporary databases for persistence tests.
- Test simulation edge cases and provider failures.
- Keep GUI smoke tests focused on startup and essential navigation.

When reporting results, include the command, Python version, operating system and pass/fail/skip counts. Do not claim tests pass unless they were run against the submitted version.
