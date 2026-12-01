# Tech stack

- `backend/`: FastAPI and SQLite. Every API operation has an `operation_id`, a one-line docstring and no optional inputs. Paying a claim is a separate operation that takes the amount.
- `agent/`: LangChain's `create_agent` on OpenRouter. A queue agent plans and delegates work. Each claim attempt starts with a fresh agent that retrieves claim records, instructions and reference sections through the backend API. The named-claim entry point takes a claim ID and thread ID. The default is `deepseek/deepseek-v4.1-flash` with low reasoning effort. Set `MODEL_NAME` to override it.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests.
- `data/`: the business data the backend starts from. The agent never sees `data/evals/`, which holds the answer key.

Python 3.12 with uv, all in the root `pyproject.toml`. Node 26. The OpenRouter key is `OPENROUTER_API_KEY` in `.env`.
