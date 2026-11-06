# Status

Phase 1 of the claims pilot is built. The backend seeds the 25 queue claims and supporting policy, customer, plan and handler records into a local SQLite database. It serves the queue, full claim context, policy wording and read-only agent instructions.

The decision workflow, claim agent and handler dashboard are still to come.

## Run

Install dependencies with `uv sync` and `npm install`, then run `npm run dev` from the repository root. The backend uses `data/undercover.sqlite3` by default; set `UNDERCOVER_DB_PATH` to use another local database path.
