# Synthetic Market V1 — Desktop GUI & CLI

Synthetic Market V1 is a local Python desktop application (PySide6) and CLI tool for running synthetic consumer product evaluations against reproducible customer populations using either a deterministic offline **MOCK** provider or **Google Gemini**.

> **Important:** Synthetic Market produces AI-generated or rule-based MOCK evaluations. Results are research estimates for exploration and prototyping, **not** real consumer survey data or purchase forecasts.

---

## Features

### Desktop GUI (`gui_main.py`)
Modern dark-themed PySide6 workbench with 8 sidebar pages:

1. **Dashboard** — KPI summary cards (saved products, simulations, evaluations, Gemini API status), quick actions, recent simulations table, and latest simulation decision chart.
2. **Add Product** — Three input methods followed by a mandatory editable **Product Review** screen with color-coded provenance badges (`Extracted from webpage`, `Identified from image`, `Entered manually`, `Missing information`):
   - **A. Product URL**: Extracts public JSON-LD (`schema.org/Product`) and Open Graph metadata (name, description, price, currency, image preview). Detects and stops gracefully on blocked/login/CAPTCHA pages — never bypasses protections.
   - **B. Product Images**: Multi-image upload (PNG, JPG, JPEG, WEBP) with thumbnail previews, remove buttons, and optional Gemini Vision analysis that strictly reports visible characteristics without inventing price, warranty, material, or quality claims.
   - **C. Manual Product Entry**: Full form covering name, category, brand, price, currency, description, quality description, material, durability, warranty, features, specifications, target audience, and notes.
   - Nothing is saved until you click **Confirm & Save Product**.
3. **Product Library** — Grid view with persisted image thumbnails, price, category, warranty, search filter, View details dialog, Edit, Delete (with confirmation), and **Select for Simulation**.
4. **Simulation Center** — Select a saved product (with optional price override), customer population source/size, and **MOCK** vs **GEMINI** mode. Runs in a background thread (`QThread`) with live progress bar, evaluation counters, log feed, and Cancel support. MOCK runs are clearly tagged.
5. **Market Results** — Acceptance/conditional/rejection rates, average purchase interest, decision & purchase-interest charts, segment analysis (occupation, income level, price sensitivity band), common objections & suggestions, searchable/filterable customer feedback table, and **CSV / Markdown** report exports.
6. **Price Experiments** — Compare multiple price points on the exact same customer population side by side with a comparison table and Matplotlib elasticity charts.
7. **Customer Population** — Inspect existing populations with income/occupation charts and generate new reproducible populations by `count` and `seed`.
8. **Settings** — View runtime configuration and Gemini API key status (`Configured` / `Not configured`). API keys are **never** displayed or stored in SQLite.

### Command-Line Interface (`main.py`)
All original CLI commands remain intact:
```bash
python main.py generate-customers --count 200 --seed 42
python main.py add-product --file data/products/sample_product.json
python main.py list-products
python main.py simulate --product P001 --mode mock --limit 200
python main.py simulate --product P001 --price 70 --experiment "SoundX at 70" --mode mock
python main.py compare --product P001
python main.py report --simulation 1
```

---

## Requirements & Installation

- Python **3.12**

```bash
pip install -r requirements.txt
```

### Optional Gemini Configuration
Copy `.env.example` to `.env` and set your API key to enable **GEMINI** simulation mode and optional image vision analysis:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash
BATCH_SIZE=5
MAX_WORKERS=3
MAX_RETRIES=3
REQUEST_TIMEOUT_S=60
```

Without an API key, the application works fully offline in **MOCK** mode.

---

## Launch the Desktop GUI

From the project directory (`synthetic_market`):

```bash
python gui_main.py
```

---

## Running Tests

```bash
pytest -v
```
