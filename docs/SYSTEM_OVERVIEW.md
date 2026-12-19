# Synthetic Market — System Overview

## Purpose
Synthetic Market is a desktop market-simulation application for exploring how a synthetic customer population may respond to a product and its price. It supports repeatable scenario exploration; its outputs are simulated signals, not verified opinions from real consumers.

## V1 capabilities represented in the source tree
- Product entry and product-library workflows.
- Synthetic customer population creation/loading.
- Simulation and price-experiment workflows.
- AI provider abstraction, Gemini integration and a mock provider.
- Local database persistence.
- Metrics, tabular analysis and report generation.
- Desktop GUI with separate pages and reusable widgets.
- Product image analysis, storage and extraction services.

Verify each workflow in the running application before describing it as fully implemented in a presentation.

## Typical workflow
1. Prepare or select a product.
2. Create or load a synthetic customer population.
3. Configure and run a simulation or price experiment.
4. Review evaluations and summary metrics.
5. Inspect or export available results.

## Project layout
```text
ai/          Provider interfaces, implementations, prompts and parsing
analysis/    Metrics, dataframe preparation and reports
config/      Application settings
data/        Sample inputs and generated data/exports
database/    Database initialization and repository operations
engine/      Population, product, experiment and simulation logic
gui/         Main window, pages, widgets, theme and workers
models/      Domain data models
services/    Image analysis, storage and extraction
tests/       Automated tests
```

## Limitations
Results depend on synthetic profiles, product data, prompts, provider/model behavior and configuration. They should not be treated as market research or statistically representative customer evidence.

See [System Architecture](SYSTEM_ARCHITECTURE.md), [Simulation Flow](SIMULATION_FLOW.md), [Database Schema](DATABASE_SCHEMA.md), [AI Integration](AI_INTEGRATION.md), [GUI Guide](GUI_GUIDE.md), [Testing](TESTING.md) and [Development Roadmap](DEVELOPMENT_ROADMAP.md).
