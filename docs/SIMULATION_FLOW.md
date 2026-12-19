# Simulation Flow

## Purpose
The simulation workflow evaluates a product against a synthetic customer population and collects the resulting evaluations.

## Conceptual workflow
1. **Product input:** select or provide product details.
2. **Population input:** load or create synthetic customer profiles.
3. **Experiment setup:** configure the scenario using options exposed by the current GUI.
4. **Evaluation:** process customers using the configured AI provider or mock provider.
5. **Parsing:** interpret provider output into the application's expected structure.
6. **Persistence:** store supported simulation data through the database layer.
7. **Analysis:** prepare metrics, tabular results and reports.
8. **Presentation:** display results in the GUI and use available export functionality.

## Interpretation
A generated evaluation is not a real customer's opinion. Output quality depends on profile data, product description, prompt, provider/model and response validation.

## Reproducibility
Where supported, record product details, price, population source/settings, provider/model, prompt/configuration version, run identifier and timestamp. Confirm the exact persisted fields in the current models and database code.

## Failure diagnosis
When a run fails, inspect the error output and the relevant provider, parser, engine and repository modules. Provider rate limits, invalid responses and persistence errors should be handled explicitly.
