# Synthetic Market 

### AI-Powered Synthetic Consumer Research Platform
 ![alt text](app_icon.png)

Synthetic Market is a Python-based desktop application that simulates how different customer profiles might respond to a product, its features, and its pricing.

It helps users explore potential market reactions, analyze customer preferences, identify common objections, and compare pricing strategies using reproducible synthetic customer populations.

The application supports two evaluation modes:

- **Gemini AI:** Uses Google's Gemini API to generate AI-based customer evaluations.
- **MOCK:** Uses an offline, rule-based provider for simulations without an API key.

> **Important:** Synthetic Market generates simulated evaluations, not real consumer opinions. Its results are exploratory research estimates, not verified market research, actual purchase behavior, or guaranteed sales forecasts.

---

## 1. Key Features

### Dashboard
![alt text](Dashbord.png)
- Overview of saved products and simulations.
- Evaluation statistics.
- Gemini API configuration status.
- Recent simulation history.
- Quick navigation and decision charts.

### Product Workspace

Three ways to add products:

- **Product URL:** Extracts publicly available product information using JSON-LD and Open Graph metadata.
- **Product Images:** Upload multiple product images and optionally use Gemini Vision to identify visible characteristics.
- **Manual Entry:** Enter product details, specifications, materials, features, warranty, target audience, and other information.

Every product goes through an editable review screen before being saved.

### Product Library
- Browse saved products.
- View product details and images.
- Search the product collection.
- Edit and delete products.
- Select products for simulation.

### Customer Population Studio
- Generate synthetic customer profiles.
- Configure population size and random seed.
- Reproduce populations using the same seed.
- Inspect customer characteristics.
- Explore income and occupation distributions.

### Simulation Center
![alt text](simulations-1.png)
- Select a saved product.
- Choose a customer population.
- Configure the evaluation mode.
- Run simulations with progress tracking.
- View evaluation counters and logs.
- Cancel running simulations.

Long-running operations execute in background threads to keep the interface responsive.

### Market Results
Analyze simulated customer responses through:

- Acceptance, conditional acceptance, and rejection rates.
- Average purchase-interest scores.
- Decision distribution charts.
- Customer segmentation.
- Common objections and suggestions.
- Individual customer feedback.
- CSV and Markdown report exports.

### Price Experiments
Compare multiple product prices using the same synthetic customer population.

This allows users to explore how changing prices may affect simulated purchase interest and customer decisions.

### Settings
- View application configuration.
- Check Gemini API configuration status.
- Review runtime settings without exposing API credentials.

---

## 2. Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.12 |
| Desktop GUI | PySide6 |
| AI provider | Google Gemini API |
| AI integration | Google Gen AI SDK |
| Data validation | Pydantic |
| Database | SQLite |
| Data analysis | Pandas, NumPy |
| Visualization | Matplotlib |
| Web extraction | Requests, BeautifulSoup4 |
| Image processing | Pillow |
| Configuration | python-dotenv |
| Testing | Pytest |

---

## 3. Project Architecture

The application separates its interface, simulation engine, database, AI providers, and analytics into independent modules.

```text
synthetic_market/
│
├── main.py
├── gui_main.py
│
├── ai/
│   ├── factory.py
│   ├── provider.py
│   ├── mock_provider.py
│   ├── gemini.py
│   ├── prompts.py
│   └── response_parser.py
│
├── analysis/
│   ├── metrics.py
│   ├── dataframe.py
│   └── reports.py
│
├── config/
│   └── settings.py
│
├── database/
│   ├── db.py
│   └── repository.py
│
├── engine/
│   ├── population.py
│   ├── customer_loader.py
│   ├── product_loader.py
│   ├── simulation.py
│   └── experiment.py
│
├── models/
│   ├── product.py
│   ├── customer.py
│   └── evaluation.py
│
├── services/
│   ├── product_extractor.py
│   ├── image_storage.py
│   └── image_analyzer.py
│
├── gui/
│   ├── main_window.py
│   ├── theme.py
│   ├── workers.py
│   ├── pages/
│   └── widgets/
│
├── tests/
│
├── data/
│   ├── customers/
│   ├── products/
│   └── exports/
│
├── requirements.txt
├── setup.bat
├── run.bat
└── README.md
```

### Architecture principles

- **Provider abstraction:** The simulation engine can use different AI evaluation providers.
- **Offline capability:** The MOCK provider allows simulations without an external AI service.
- **Separation of concerns:** GUI, database, analytics, and simulation logic are maintained in separate modules.
- **Data persistence:** SQLite stores application data.
- **Background execution:** PySide6 workers handle time-consuming tasks.
- **Structured evaluation:** Pydantic models validate application data and evaluation results.

For more technical details, see `ARCHITECTURE.md`.

---

## 4. Installation

### Requirements

- Windows 10 or Windows 11.
- Python 3.12.
- Internet connection for dependency installation and Gemini functionality.

### Quick Setup

1. Download or clone the repository.
2. Open the `synthetic_market` project directory.
3. Double-click `setup.bat`.
4. Wait for dependency installation to finish.
5. Double-click `run.bat`.

The setup script creates a virtual environment and installs the required dependencies.

### Manual Setup

Open PowerShell inside the project directory:

```powershell
py -3.12 -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

pip install -r requirements.txt
```

Launch the desktop application:

```powershell
python gui_main.py
```

---

## 5. Gemini API Configuration

Gemini is optional. The application can run offline using the MOCK provider.

To enable Gemini:

1. Obtain a Gemini API key from Google AI Studio.
2. Copy `.env.example` and rename the copy to `.env`.
3. Add your API key.

Example configuration:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash

BATCH_SIZE=5
MAX_WORKERS=3
MAX_RETRIES=3
REQUEST_TIMEOUT_S=60
```

Keep `.env` private. Never upload API keys to GitHub or include them in project submission archives.

---

## 6. Command-Line Interface

Synthetic Market also retains a command-line interface.

Examples:

Generate 200 synthetic customers:

```bash
python main.py generate-customers --count 200 --seed 42
```

Add a product:

```bash
python main.py add-product --file data/products/sample_product.json
```

List saved products:

```bash
python main.py list-products
```

Run an offline simulation:

```bash
python main.py simulate --product P001 --mode mock --limit 200
```

Run a simulation with a custom price:

```bash
python main.py simulate --product P001 --price 70 --experiment "SoundX at 70" --mode mock
```

Compare experiments:

```bash
python main.py compare --product P001
```

Generate a report:

```bash
python main.py report --simulation 1
```

---

## 7. Testing

The project uses Pytest.

Run the test suite from the project directory:

```bash
pytest -v
```

The tests cover major application components, including:

- Product models and product management.
- Customer population generation.
- Database operations.
- AI providers and response parsing.
- Simulation logic.
- Analytics and reporting.
- Product URL extraction.
- Image storage and analysis.
- GUI smoke tests.

---

## 8. AI-Assisted Development

AI tools were used as development assistants during the creation and improvement of Synthetic Market.

**Development assistance:**
- Claude Code — implementation assistance, code review, debugging, and development support.
- GitHub Copilot CLI — coding assistance and development support.

**Runtime AI integration:**
- Google Gemini API — synthetic customer evaluations and optional product-image analysis.

AI-generated suggestions and code were reviewed and integrated into the project as part of the development process. AI assistance does not replace testing, verification, or engineering decisions.

---

## 9. Limitations and Future Development

Synthetic Market V1 is a prototype and has limitations.

- Synthetic customer profiles do not represent a statistically validated sample of real consumers.
- Gemini responses can vary between runs.
- Product URL extraction depends on publicly accessible webpage metadata.
- Image analysis is limited to characteristics visible in uploaded images.
- MOCK evaluations are heuristic and should not be interpreted as genuine AI research.
- API availability, rate limits, and network connectivity can affect Gemini simulations.

Potential future improvements include:

- More advanced customer behavior models.
- Expanded market segmentation.
- Improved experiment comparison.
- Additional AI provider integrations.
- More comprehensive validation and research metrics.
- Enhanced data visualization and reporting.

---

## 10. Responsible Use

Synthetic Market is designed for experimentation, education, and exploratory product research.

Do not use its simulated acceptance rates or purchase-interest scores as substitutes for real surveys, controlled experiments, or professional market research.

Always distinguish synthetic evaluations from real-world customer evidence.

---

## 11. Hackathon Project

**Project:** Synthetic Market V1  
**Category:** Artificial Intelligence / Market Simulation / Desktop Software  
**Primary language:** Python

The goal is to make exploratory consumer research more accessible by allowing users to create synthetic populations, evaluate products, experiment with pricing, and inspect structured results through a desktop application.

---

## Acknowledgements

Built with Python and the open-source ecosystem, with development assistance from Claude Code and GitHub Copilot CLI, and optional AI-powered evaluations through Google Gemini.

## CREATED BY BAMBOO PANDAS 
## KRISTAL POUDEL 
## DIPSON ARYAL
## PRANAWA POUDEL
