# Status

Phases 1 through 3 of the claims pilot are built. The backend seeds the 25 queue claims and supporting policy, customer, plan and handler records into a local SQLite database. It serves the queue, full claim context, policy wording and read-only agent instructions.

The agent reviews claims through backend APIs, records an approve/decline/refer decision and reports ordered progress events. The backend enforces handler sign-off for approved payouts over $1,000 and records only simulated payments after the gate is satisfied. A failed agent run returns the claim to the waiting queue.

The handler dashboard and integrated browser workflow are still to come.

## Run

Install dependencies with `uv sync` and `npm install`, then run `npm run dev` from the repository root. The backend uses `data/undercover.sqlite3` by default; set `UNDERCOVER_DB_PATH` to use another local database path. Agent runs use `OPENROUTER_API_KEY` and the default `openai/gpt-6-luna` model unless `MODEL_NAME` is set.
