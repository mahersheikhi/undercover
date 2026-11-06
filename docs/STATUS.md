# Status

Phases 1 and 2 of the claims pilot are built. The backend seeds the 25 queue claims and supporting policy, customer, plan and handler records into a local SQLite database. It serves the queue, full claim context, policy wording and read-only agent instructions.

The workflow supports review start, approve/decline/refer decisions, handler sign-off for approved payouts over $1,000 and simulated payment recording. The backend blocks over-limit payment until sign-off and requires the payment amount to match the approved payout.

The claim agent, progress view and handler dashboard are still to come.

## Run

Install dependencies with `uv sync` and `npm install`, then run `npm run dev` from the repository root. The backend uses `data/undercover.sqlite3` by default; set `UNDERCOVER_DB_PATH` to use another local database path.
