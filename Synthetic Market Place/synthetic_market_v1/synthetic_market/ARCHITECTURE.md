# Synthetic Market V1 — Architecture

## Overview

Synthetic Market V1 separates its **core simulation engine**, **persistence layer**, **analytics**, **input services**, and **desktop GUI** into distinct packages. The desktop GUI reuses the existing engine, Pydantic models, SQLite repository, and Pandas analysis functions without duplicating business logic.

```
synthetic_market/
├── gui_main.py                 # PySide6 desktop entry point
├── main.py                     # CLI entry point (preserved)
├── config/settings.py          # Environment & .env configuration (API key repr=False)
├── models/                     # Pydantic v2 models
│   ├── product.py              # Product (backward-compatible extended optional fields)
│   ├── customer.py             # Customer, Personality, Preferences
│   └── evaluation.py           # Decision enum, EvaluationResult
├── database/
│   ├── db.py                   # SQLite schema, PRAGMA foreign_keys, idempotent migrations
│   └── repository.py           # ALL SQL lives here (parameterized, transactional)
├── ai/                         # AIProvider abstraction (MockProvider, GeminiProvider)
├── engine/                     # Population generator, simulation runner, experiment orchestrator
├── analysis/                   # Pandas DataFrames, summary/segment/comparison metrics, CSV/MD reports
├── services/                   # GUI support services (pure logic, no Qt imports)
│   ├── product_extractor.py    # Public URL JSON-LD + Open Graph extractor (anti-bot aware)
│   ├── image_storage.py        # Safe UUID-based image persistence under data/product_images/
│   └── image_analyzer.py       # Optional Gemini Vision (visible characteristics only)
├── gui/                        # PySide6 dark-themed UI
│   ├── theme.py                # Palette and global QSS stylesheet
│   ├── workers.py              # QThread background workers (network, Gemini, simulation, price sweep)
│   ├── main_window.py          # Sidebar navigation, header bar, QStackedWidget
│   ├── widgets/                # KpiCard, SourceBadge, ImageCard, DarkChartCanvas
│   └── pages/                  # 8 application pages
└── tests/                      # Pytest suite (backend + services + offscreen GUI smoke tests)
```

---

## Key Engineering Decisions

### 1. Single Source of Truth for SQL
Every SQL statement resides in `database/repository.py`. Schema initialization and idempotent migrations live in `database/db.py`.

Safe migration `v1` adds the `product_images` table (`FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE`) and records applied versions in `schema_migrations`, preserving all existing databases seamlessly.

### 2. Thread Safety & GUI Responsiveness
All potentially slow operations run inside `QThread` subclasses in `gui/workers.py`:
- `UrlExtractWorker` — fetches webpage metadata and image preview bytes.
- `ImageAnalysisWorker` — calls Gemini Vision.
- `SimulationWorker` — executes `engine.experiment.run_experiment(...)` with a `threading.Event` cancel flag.
- `PriceExperimentWorker` — runs multiple price points sequentially on the same customer population.

Each worker thread opens and closes its own SQLite connection rather than sharing connections across threads.

### 3. Honest Provenance & Anti-Fabrication
- Product fields track their origin in `Product.field_sources` (`webpage`, `image`, `manual`, `missing`) and display color-coded badges on the Product Review screen before saving.
- `services/product_extractor.py` detects HTTP 401/403/429 and CAPTCHA/challenge pages and stops with a clear message instead of bypassing protections.
- `services/image_analyzer.py` instructs Gemini to report only clearly visible product attributes and never invent prices, warranties, materials, or durability ratings.
- `MockProvider` evaluations are always explicitly labeled `[MOCK]` / `MOCK (rule-based, NOT Gemini)` in the UI and exported reports.

### 4. Security & Persistence
- `GEMINI_API_KEY` is excluded from `Settings.__repr__`, redacted in Gemini error messages, never shown in the GUI, and excluded from packaged archives.
- Uploaded and downloaded product images are stored under `data/product_images/<product_id>/<uuid>.<ext>`, preventing path traversal and persisting across app restarts.
