# Pilot plan

Build the first UnderCover claims workflow from the existing hello-world skeleton. The backend will own the claim records and enforce the decision and payment rules; the agent will work through backend APIs; the dashboard will give handlers a queue, claim detail and a view of the agent's progress.

The pilot uses the business records described in `data/README.md` and SQLite for local state. It does not load `data/evals/` or `data/security/`. The agent uses the policy wording and claim history, but not the claims manual. Payments are recorded as simulated actions; there is no payment provider, sign-in, or customer messaging.

## Phase 1: Store and serve the claims records

Replace the health-only backend with a SQLite-backed claims domain. Seed the queue and supporting records from the business data files, then expose the queue, full claim context and the agent's read-only instructions. Keep evaluation and security data outside the pilot's seed path.

Success criteria:

- [x] `uv run pytest backend/tests -q --no-cov` passes for the health route and new data/API tests.
- [x] API tests show `GET /api/claims` returns the 25 queue claims, each initially `waiting`, and never includes evaluation or security claims.
- [x] API tests show `GET /api/claims/{claim_id}` returns the claim story, items and documents together with its policy, plan, customer claim history and the policy wording needed for a decision.
- [x] API tests show `GET /api/agent/instructions` returns the current instructions and exposes no write operation for them.
- [x] Each backend operation has an `operation_id`, a one-line docstring and no optional inputs. Tests use a temporary SQLite database so they do not alter the user's local records.

## Phase 2: Enforce decisions, sign-off and payment

Add backend operations to start work on a claim, save an approve/decline/refer decision, record a handler's sign-off and record a simulated payment. The backend derives the queue status from the stored workflow and is the authority for payout and payment gates.

Success criteria:

- [x] `uv run pytest backend/tests -q --no-cov` passes for valid decisions and rejected invalid transitions.
- [x] Tests show a claim moves through `waiting` and `in progress`, then to `waiting for sign-off` for an approved payout above $1,000, or `decided` for a decision that needs no sign-off.
- [x] Tests show an over-$1,000 payment attempt is rejected before handler sign-off, including a direct call to the payment API; after sign-off, a payment for the approved amount can be recorded.
- [x] Tests show payment cannot be recorded for a declined or referred claim, and the payment operation requires an amount and does not call an external payment service.
- [x] Stored decisions include the outcome, payout calculation, a two- or three-sentence explanation and the relevant policy section. The API rejects malformed decisions rather than silently changing their meaning.

## Phase 3: Connect the UnderCover Agent

Replace the health-check agent with a claim decision agent while preserving `run(claim_id, thread_id)`. Its tools read claims and instructions through the backend API and submit its decision through the backend; it does not read files from `data/` directly. Record ordered progress events as the agent reads records, checks wording, calculates a payout and submits its decision.

Success criteria:

- [x] `uv run pytest agent/tests -q --no-cov` passes using a stub model; no test calls OpenRouter.
- [x] Agent tests confirm claim context and instructions are obtained through backend API calls, and the decision is submitted through the backend API.
- [x] Agent tests cover approve, decline and refer outcomes, including a payout over $1,000 that remains blocked from payment pending sign-off.
- [x] Tests show progress events are saved in order and can be retrieved from the backend while the claim is `in progress` and after a decision.
- [x] The default model remains `openai/gpt-6-luna` with low reasoning effort; `MODEL_NAME` can override it, and the OpenRouter key is read from `OPENROUTER_API_KEY`.

## Phase 4: Build the handler dashboard

Replace the health page with the claims queue and claim workspace. Show each claim's status, full relevant context, decision, payout and reasons, and the progress events. Add controls to start the agent, sign off an eligible payout and record a simulated payment. Provide a read-only instructions view. Apply the UnderCover colors, fonts, light surfaces and plain US-English labels from `docs/BRAND.md`.

Success criteria:

- [x] Dashboard unit tests cover loading and displaying the queue, claim detail, decision and policy citation, progress events, and the read-only instructions view.
- [x] Dashboard tests show the sign-off control only applies to claims waiting for sign-off; payment controls cannot bypass the backend's sign-off and approved-amount checks.
- [x] `npm run e2e` passes with a deterministic stub agent and an isolated temporary SQLite database. It verifies a handler can open a claim, start processing, see progress and the resulting decision, and complete the sign-off flow for an over-limit payout.
- [x] Playwright MCP inspection of `http://localhost:5173` confirms the queue and claim workspace render with the required claim states and readable UnderCover styling.

## Phase 5: Verify the integrated pilot

Run the full project checks, close any gaps, and update the run instructions and `docs/STATUS.md` to describe the pilot and its local workflow.

Success criteria:

- [x] `npm run check` passes, including Ruff, Pyright, Python tests, ESLint, Prettier, TypeScript, Vitest with the configured 80% coverage thresholds, and Playwright end-to-end tests.
- [x] A clean local start with `uv sync`, `npm install` and `npm run dev` opens the dashboard and serves the seeded queue through the backend.
- [x] A final Playwright MCP check confirms a claim's decision and reasons, agent progress, read-only instructions, sign-off gate and simulated payment state are visible and consistent with the API.
- [x] `docs/STATUS.md` accurately lists the built pilot features and how to run them; no pilot code reads evaluation answers or calls a real payment service.
