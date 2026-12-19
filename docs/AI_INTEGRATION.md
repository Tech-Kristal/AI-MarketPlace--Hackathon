# AI Integration

## Overview
The `ai/` package separates provider selection, provider implementations, prompts and response parsing.

| File | Role indicated by module name |
|---|---|
| `factory.py` | Provider construction/selection |
| `provider.py` | Shared provider interface/abstraction |
| `gemini.py` | Gemini integration |
| `mock_provider.py` | Mock provider |
| `prompts.py` | Prompt definitions |
| `response_parser.py` | Response parsing |

Confirm exact class names, method signatures, configuration keys and response fields in the current source.

## Credentials
Keep API credentials outside source control. Use the configuration mechanism expected by the application. Never publish a real API key. If a key has been exposed, revoke it with the provider and replace it.

## Request lifecycle
Conceptually, the application selects a provider, sends evaluation context, receives a response, parses it into the expected structure and returns the result to the simulation workflow. The exact contract is defined by the provider, prompt and parser modules.

## Reliability
- Handle rate limits, timeouts and provider errors.
- Validate model output before calculations or persistence.
- Use the mock provider for tests that should not depend on network access or API quotas.
- Record provider/model details when comparing runs, where supported.

AI-generated customer evaluations are synthetic outputs, not actual survey responses.
