# ADR 0004 — One OpenAI-compatible AI client

**Status:** Accepted (Dec 2026)

## Context
All AI calls should go through Control Center. Control Center is not built yet, and contributors cloning the repo may not run it.

## Decision
- One `AIClient` interface (`chat`, `embed`) with one implementation, `OpenAICompatibleClient`.
- It talks to any OpenAI-compatible base URL, chosen by config:

| `AI_BASE_URL` | Use |
|---|---|
| `https://api.openai.com/v1` | Default until Control Center is live |
| `https://api.controlcenter.<domain>/v1` | Production once Control Center exists |
| `http://localhost:11434/v1` | Free local dev with Ollama |

- Control Center-only features (`/v1/classify`, sandboxes) get their own small client later; callers fall back to the normal path when it isn't configured.

## Consequences
- Switching provider is an env change, not a code change.
- Tests use a fake `AIClient`; no network in unit tests.
