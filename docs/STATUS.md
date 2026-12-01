# Status

The pilot claims workflow is built. The backend stores the 25 seeded claims and supporting business records in local SQLite, serves claim context and read-only agent instructions, and enforces decision, sign-off and payment rules. The UnderCover Agent reads and updates claims through the backend API and records ordered progress events. The handler dashboard provides a status-filtered queue, claim context and evidence, decision and policy basis, agent progress, a read-only instructions view, handler sign-off and simulated payment.

The harness adds queue runs and capped trials, a shared to-do list, and a fresh helper for each claim attempt. The claim timeline shows the policy wording and claims manual sections each helper read. An unsuccessful review returns to the queue for one retry. After the second failure, the dashboard marks the claim **Left for a handler**.

Approved payouts over $1,000 wait for handler sign-off. Payments are simulated. The backend seeds the business records and keeps evaluation and security fixtures separate.

## Run

From the repository root, install dependencies with `uv sync` and `npm install`, then start the backend and dashboard together:

```powershell
npm run dev
```

Open `http://localhost:5173` for the claims desk. The backend runs at `http://localhost:8000`. The default local database is `data/undercover.sqlite3`; set `UNDERCOVER_DB_PATH` before starting the backend to use another SQLite file.

Select **Run all waiting claims**, enter a trial cap and select **Run capped trial**, or select a waiting claim and choose **Run UnderCover Agent**. Agent runs use `OPENROUTER_API_KEY` and default to `deepseek/deepseek-v4.1-flash` unless `MODEL_NAME` is set. The automated tests use stubs and temporary databases.

For a live trial, stop any running development servers and start with a fresh database path from PowerShell:

```powershell
$env:UNDERCOVER_DB_PATH = Join-Path ([System.IO.Path]::GetTempPath()) ("undercover-trial-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
$env:MODEL_NAME = ""
npm run dev
```

In the dashboard choose **Run capped trial** with a limit of five. Use a fresh path for each live trial. The named and queue runs execute in the local backend process.
