# Development Roadmap

## V1 foundation in the repository
The source tree contains modules for product and customer-population workflows, simulation and price experiments, AI providers, database persistence, analysis/reporting, desktop GUI pages, product-image services and automated tests.

A module's presence does not prove that every workflow is complete. Verify features in the running application before presenting them as implemented.

## Suggested next steps

### Reliability
- Improve provider, parsing and database error messages.
- Validate product and population inputs.
- Test interrupted and repeated simulations.

### Experiment quality
- Make experiment inputs and provider/model details inspectable.
- Add saved-run comparisons.
- Clearly distinguish simulated estimates from observed data.

### Data and reporting
- Document the exact database schema.
- Validate exports and show their output locations.
- Include run metadata in reports where available.

### User experience
- Review navigation consistency.
- Improve empty, loading and error states.
- Test resizing and keyboard interaction.

### Engineering
- Add continuous integration.
- Manage dependency versions deliberately.
- Add type checking and linting where practical.
- Update documentation when interfaces change.

## Roadmap discipline
Mark each feature as **implemented**, **in progress** or **planned** based on the current code and tested application. Do not describe planned work as an existing capability.
