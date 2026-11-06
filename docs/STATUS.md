# Status

The pilot claims workflow is built. The backend stores the 25 seeded claims and supporting business records in local SQLite, serves claim context and read-only agent instructions, and enforces decision, sign-off and payment rules. The UnderCover Agent reads and updates claims through the backend API and records ordered progress events. The handler dashboard provides a status-filtered queue, claim context and evidence, decision and policy basis, agent progress, a read-only instructions view, handler sign-off and simulated payment.

Approved payouts over $1,000 wait for handler sign-off. Payment is recorded as a simulated action only; no funds are transferred. Pilot seeding does not read `data/evals/` or `data/security/`, and the agent is instructed to decide from policy wording rather than the claims manual.

## Run

From the repository root, install dependencies with `uv sync` and `npm install`, then start the backend and dashboard together:

```powershell
npm run dev
```

Open `http://localhost:5173` for the claims desk. The backend runs at `http://localhost:8000`. The default local database is `data/undercover.sqlite3`; set `UNDERCOVER_DB_PATH` before starting the backend to use another SQLite file.

Select a claim and choose **Run UnderCover Agent** to start a review. Agent runs use `OPENROUTER_API_KEY` and the default `openai/gpt-6-luna` model unless `MODEL_NAME` is set. The end-to-end browser test uses a deterministic stub and a temporary database, so it does not call a model or change the local claims database.
