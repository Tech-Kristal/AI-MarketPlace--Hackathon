# GUI Guide

## Source locations
- `gui/main_window.py` — main window and navigation.
- `gui/pages/` — individual application pages.
- `gui/widgets/` — reusable visual components.
- `gui/theme.py` — shared styling.
- `gui/icons.py` — icon definitions.
- `gui/workers.py` — background task utilities.
- `gui_main.py` — GUI entry point.

## Page modules

| Module | Intended area |
|---|---|
| `dashboard_page.py` | Dashboard |
| `add_product_page.py` | Product entry |
| `product_library_page.py` | Product library |
| `customer_population_page.py` | Customer population |
| `simulation_center_page.py` | Simulation workflow |
| `price_experiments_page.py` | Price experiments |
| `market_results_page.py` | Results |
| `settings_page.py` | Settings |

These roles are inferred from module names; confirm the current controls and behavior in the running application.

## Development guidelines
- Reuse existing widgets.
- Keep business logic out of page-layout code.
- Use shared theme and icon definitions.
- Avoid blocking the GUI event loop during long-running work.
- Provide clear loading, success and error states.
- Re-test navigation and core workflows after UI changes.
