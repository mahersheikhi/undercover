# Harness plan

Build the harness described in `docs/HARNESS.md` on top of the completed pilot. A queue agent will choose its work, maintain a visible to-do list and delegate each claim to a fresh claim agent. Both use LangChain's `create_agent`; the backend remains the authority for claim state, attempts, decisions, sign-off and simulated payments.

Keep SQLite, FastAPI, React and the existing per-claim entry point `run(claim_id, thread_id)`. Add queue-run entry points and backend APIs rather than another agent framework. The agent obtains instructions, business records and document sections through the backend API. Document lookup uses section headings and simple text search; it does not need embeddings or a vector database.

A run cap counts distinct claims admitted to the run, including claims eventually left for a handler. A retry consumes an attempt, not another place in the cap. A queue run without a cap works all waiting claims; a capped run admits at most the requested number, chosen by the agent. Work claims sequentially for this build. A named-claim run uses the same helper and recovery rules. The backend enforces these limits even if the agent asks for more work.

Only this plan changes during planning. During implementation, complete each phase with tests, check its criteria, tick them here, update `docs/STATUS.md` and commit as required by `docs/PROCESS.md`. Preserve the finished pilot plan in `docs/PLAN.md`. Do not read evaluation answers, add later-day features, create AWS resources or push.

## Phase 1: Store runs, to-do items and claim attempts

Extend the local SQLite schema without discarding existing pilot records. Store each run's mode, cap, status and final summary, its admitted claim IDs, to-do items and attempt outcomes. Provide explicit APIs to start and inspect runs, read the current run, update to-do items and claim waiting work atomically. Use required request fields, including an explicit all-claims mode, rather than optional API inputs. Prevent overlapping active queue runs and competing ownership of the same claim.

Track operational handover separately from an approve, decline or refer decision. After the first failed attempt before a decision, set the claim back to `waiting` and keep its place in the current run so the queue agent can retry it. After the second failure, flag it for a handler and exclude it from automatic selection. Keep the attempt count and reasons with the claim. Extend the pilot's existing failure cleanup to make these changes atomically and preserve any completed decision.

Success criteria:

- [x] `uv run pytest backend/tests -q --no-cov` passes against temporary databases, including upgrading an existing seeded pilot database without losing decisions or payments.
- [x] API tests show starting a run returns a run ID and active state; reading it returns persisted to-do items with `to do`, `in progress`, `done` or `left for a handler`, attempt outcomes and the final summary when available.
- [x] Tests show a positive cap admits no more than that many distinct claims, retries do not consume additional places, invalid caps are rejected and an all-claims run has no numeric cap.
- [x] Tests show conflicting run starts and claim reservations are rejected without duplicate work; a named-claim run cannot take a claim owned by another run.
- [x] Tests show the first failure returns an undecided claim to `waiting` and makes it eligible for retry in the same run. The second failure leaves it visible to handlers and excluded from subsequent automated runs, with no coverage decision or payment created.
- [x] New API operations have unique `operation_id` values, one-line docstrings and no optional inputs.

## Phase 2: Provide document lookup and readable instructions

Load the claims manual alongside the policy wording in the backend and expose a section catalog, text search and section-reading operations for these two approved documents only. Give sections stable identifiers, titles and versions. Keep the full documents available to the handler where useful, but remove whole policy wording from the claim agent's initial context. Record each section actually read as a claim event with its title, version and returned text so the claim page can show the evidence used.

Serve separate queue and claim instructions from the existing read-only instructions API. The claim instructions should give the policy wording precedence and direct the helper to review customer history and supporting evidence, then consult the relevant manual rules for referrals and payout calculations. Record the manual version for every new decision and the relevant manual sections where applicable. Keep the existing explanation, policy citation and sign-off requirements.

Success criteria:

- [x] Backend tests pass for catalog, search and read operations on wording and manual sections, including unknown documents and sections; arbitrary paths cannot be supplied.
- [x] Tests show the agent's claim-context response contains claim evidence, policy, plan and customer history without either whole reference document.
- [x] Reading a section records the actual returned content and its source on the correct claim; search results alone are not presented as sections read.
- [x] Tests verify the instructions API returns both instruction sets, exposes no instruction-edit operation and no longer tells the claim agent to ignore the manual.
- [x] Tests verify decision records support the manual's version and relevant references while preserving policy citations and the two- or three-sentence explanation.
- [x] Seeding and lookup use only the specified business files; tests verify evaluation and security directories are never read.

## Phase 3: Give each claim a fresh agent and real tool progress

Refactor the claim agent into a focused helper with tools to obtain its own claim context, find and read document sections, submit a decision and request an eligible simulated payment. Initialize each invocation with only its claim ID and fresh messages. Give each attempt its own thread identity; do not share another claim's evidence or conversation. Record actual tool activity and outcomes on the claim, replacing progress messages that merely describe an intended assessment.

Keep `run(claim_id, thread_id)` working through this same path. Return a concise, structured result to the queue agent: claim ID, decision and payout, or failure reason. Keep the full conversation and medical or customer details out of the parent agent's context. Change the default to `deepseek/deepseek-v4.1-flash` with low reasoning effort and preserve `MODEL_NAME` and `OPENROUTER_API_KEY` configuration.

Success criteria:

- [x] `uv run pytest agent/tests -q --no-cov` passes with stub models and mocked backend calls; no test contacts OpenRouter.
- [x] Tool-call tests show the helper fetches context and instructions through APIs, selects and reads relevant sections, and submits approve, decline and refer decisions through the backend.
- [x] Stub scenarios cover manual-based third-claim referral, wild-animal interpretation and meals without receipts using supplied business rules, without reading evaluation answers.
- [x] Tests show two claims and a retried claim start with fresh helper messages; the parent receives only concise outcome data.
- [x] Tests show tool reads, decision submissions, rejected operations and payment results appear as ordered events on the correct claim.
- [x] Tests confirm the DeepSeek default, low reasoning effort for the default configuration, the environment model override and continued support for a named-claim run.
- [x] Existing sign-off and simulated payment tests still pass, including the boundary at $1,000 and blocking an over-limit payment before sign-off.

## Phase 4: Orchestrate the queue and recover from failures

Add the queue agent with tools to inspect eligible claims, create and update its stored to-do list, delegate one claim at a time and inspect authoritative run results. Let the model choose claim order and maintain its plan. Keep the tools' responses compact by returning queue identifiers, task states and concise outcomes. Use bounded provider retries, tool deadlines and model step limits. Require the current attempt ID for claim-agent writes so that a late response from a timed-out attempt cannot change the claim after it has returned to the queue.

Treat an exception, timeout or helper return without a saved decision as an unsuccessful attempt. Continue to other work, retry the released claim once, and leave it for a handler after its second failure. After an ambiguous write, read back the claim before taking another action. A saved decision finishes the review. If an eligible simulated payment is still missing, retry only the payment after checking the stored amount and sign-off state. A payout above $1,000 remains subject to handler sign-off. If the queue agent stops early, give it the remaining eligible IDs and a bounded chance to resume. If it still cannot finish, release unfinished ownership and show an incomplete run with the work left.

Before accepting completion, check backend state for waiting work within the cap. With a cap of five, this includes retryable admitted claims and unused places if waiting claims remain. At a full cap, waiting claims outside the run are deliberately untouched. With no cap, any waiting claim must be accounted for. The agent then writes a short summary of outcomes, payouts awaiting sign-off and claims left for handlers.

Success criteria:

- [x] Stub tests show the queue agent chooses a non-default claim order, creates a to-do list, updates it during delegation and saves a short final summary.
- [x] With 25 waiting claims, a cap-five test works exactly five distinct claims and leaves the other 20 waiting; an uncapped test works the whole queue, and a named-claim test touches only that claim.
- [x] Tests inject provider errors, tool failures and timeouts: other claims continue, an undecided first failure is retried and a second failure is left for a handler.
- [x] Tests simulate errors after a decision commit and after a payment commit, then repeat requests; the stored decision and payment each remain single and unchanged.
- [x] A timeout test verifies that a late decision or payment from the expired attempt is rejected once the claim is released, and that the second attempt can finish normally.
- [x] Tests show a helper that returns without deciding counts as a failure, and a queue agent that reports completion too early triggers the missed-work check and recovery.
- [x] Tests show the final check catches omitted admitted claims and unused cap capacity without processing claims beyond the cap.
- [x] Tests show bounded retry and step exhaustion cannot cause an endless loop or leave owned claims in progress; the run records an accurate failure and claim dispositions.

## Phase 5: Show queue work and section reads in the dashboard

Add queue-run controls for all waiting claims or a positive trial cap, retaining the existing named-claim action. Poll the current run alongside the queue and display its to-do list, attempt status and final summary. Disable conflicting actions while a run is active and surface backend validation errors. Expand claim activity to show the sections read, retry reasons and operational referrals. Show queue and claim instructions as separate read-only sections.

Use the existing UnderCover components, fonts, colors and plain US-English labels. Preserve handler sign-off and simulated payment controls.

Success criteria:

- [x] Dashboard unit tests cover capped and all-claims starts, invalid caps, active-run controls, polling, all four to-do states, errors and the final summary.
- [x] Dashboard tests cover named-claim runs, both instruction sets, section content and versions, retry events and claims left for handlers.
- [x] `npm run e2e` passes with deterministic stub agents and an isolated database, covering a capped queue run, a retried claim, a twice-failed claim and an over-$1,000 approval awaiting sign-off.
- [x] Playwright MCP inspection of `http://localhost:5173` confirms the to-do list visibly changes while a run works, claim pages show actual sections read, and instructions remain read only.
- [x] Browser inspection confirms readable layout at desktop and narrow widths, clear loading/error states, and working sign-off and simulated payment controls.

## Phase 6: Verify the harness and document the product

Update `docs/SPEC.md` to make the manual part of decision handling and describe queue runs and recovery. Update `docs/TECH_STACK.md` for the model default and queue and claim agents, and `docs/STATUS.md` with the implemented behavior, trial cap, reseeding steps and recovery limits. For the trial, use the existing `UNDERCOVER_DB_PATH` setting with a fresh SQLite path and seed it at startup. Document the PowerShell steps for a fresh trial database and starting a capped run.

Run the full checks, then demonstrate the requested five-claim live trial. For every real-model run, reseed first and cap the run at five, as the brief requires. Use an isolated trial database seeded from the same business files to preserve the student's existing local workflow. Ensure the trial uses the default model rather than an environment override, without exposing keys. Observe the to-do list and each claim's events in the browser, and report actual results; a missing key or unavailable provider must be reported as a validation gap rather than a passing live check.

Success criteria:

- [x] `npm run check` passes all format, lint, type, unit, coverage and Playwright checks without weakening rules or thresholds; automated tests never call a real model.
- [x] Tests show starting with a fresh database path seeds 25 waiting claims with empty run and attempt history. Restarting with an existing path preserves its claims and run history.
- [x] After reseeding the isolated trial database, a default-model run capped at five works five distinct claims without manual intervention; the remaining 20 stay waiting.
- [x] Playwright MCP observation confirms the live to-do list fills and completes, each worked claim shows its steps and reference sections, and the final summary agrees with stored outcomes.
- [x] Direct API checks after the live trial confirm no duplicate decisions or payments and no over-$1,000 payment without handler sign-off.
- [x] `docs/SPEC.md`, `docs/TECH_STACK.md` and `docs/STATUS.md` accurately describe the delivered harness and tested Windows commands. Record check results and any live-trial limitation in the implementation handoff.

## Implementation results

`npm run check` passed with 35 Python tests, 8 dashboard tests and 2 Playwright tests. Python coverage was 92.46% and dashboard statement coverage was 86.81%.

The isolated DeepSeek V4.1 Flash trial completed five reviews and left 20 claims waiting. Each worked claim recorded its reference reads and one decision. Four simulated payments were recorded once each. The $3,750 approval remained unpaid pending handler sign-off. The trial verified workflow behavior without scoring decision accuracy.

The browser tests now use dedicated stub-server ports and reject existing servers. This prevents a test from sending requests to a running development or live trial server.
