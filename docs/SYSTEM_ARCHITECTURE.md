# System Architecture

## Overview
The project is organized as a modular Python application. The GUI, simulation engine, AI provider layer, persistence layer, analysis code and supporting services have separate responsibilities.

## Major components

| Package | Responsibility |
|---|---|
| `gui/` | Desktop window, navigation pages, reusable widgets and workers |
| `engine/` | Population/product loading, experiment coordination and simulation |
| `ai/` | Provider abstraction, provider implementations, prompts and response parsing |
| `models/` | Structured domain objects |
| `database/` | Database initialization and repository-level access |
| `analysis/` | Metrics, dataframe preparation and reports |
| `services/` | Product-image analysis, storage and extraction |
| `config/` | Application configuration |
| `tests/` | Automated tests |

## Conceptual data flow
```text
User
 |
 v
Desktop GUI
 |
 v
Simulation / experiment engine
 |                         |
 v                         v
AI provider layer       Database/repository
 |                         |
 v                         v
Customer evaluations    Persisted data
             \           /
              v         v
             Analysis and reports
                      |
                      v
                 GUI / exports
```
This is a conceptual overview. Confirm exact call directions and data contracts against the current source before changing interfaces.

## Design principles
- Keep UI, domain logic, persistence and analysis responsibilities separate.
- Route AI calls through the provider layer.
- Validate structured inputs and parsed outputs.
- Keep long-running work out of the GUI event loop; use existing worker utilities where appropriate.
- Add or update tests when changing behavior.
