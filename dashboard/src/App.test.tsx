import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { AgentRun } from "./types";

type TestStatus =
  "waiting" | "in progress" | "waiting for sign-off" | "decided";

interface TestEvent {
  event_id: number;
  step: string;
  detail: string;
  created_at: string;
}

interface FetchCall {
  url: string;
  options?: RequestInit;
}

function requestUrl(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.pathname;
  return input.url;
}

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json" },
  });
}

function setupApi(initialStatus: TestStatus = "waiting", failQueue = false) {
  const decision = {
    decision: "approve" as const,
    payout: 2400,
    calculation: "$2,400.00 within the plan maximum.",
    explanation:
      "The treatment followed a sudden injury. The amount is within the plan limit.",
    policy_section: "Section 7: Emergency Medical",
  };
  const context = {
    claim: {
      claim_id: "CLM-1003",
      customer_id: "CUS-3003",
      claim_type: "emergency_medical",
      submitted_on: "2026-07-06",
      incident_date: "2026-06-27",
      incident_location: "Lisbon, Portugal",
      summary: "Hospital visit abroad after a fall, fractured wrist",
      story: "I slipped on wet cobblestones and fractured my wrist.",
      items: [
        { description: "Hospital visit", category: "medical", amount: 3800 },
      ],
      amount_claimed: 3800,
      documents: [
        {
          name: "Hospital report",
          type: "medical_record",
          content: "The patient was treated for a wrist fracture.",
        },
      ],
      status: initialStatus,
      decision: initialStatus === "waiting for sign-off" ? decision : null,
      signed_off_by: null as string | null,
      paid_amount: null as number | null,
    },
    policy: {
      policy_id: "POL-2003",
      plan: "premium",
      add_ons: [],
      purchased_on: "2026-05-01",
      trip: {
        destination: "Lisbon, Portugal",
        departs_on: "2026-06-20",
        returns_on: "2026-06-30",
      },
      travelers: ["Aiko Tanaka"],
    },
    plan: { name: "UnderCover Premium" },
    customer: {
      customer_id: "CUS-3003",
      name: "Aiko Tanaka",
      previous_claims: [
        {
          claim_id: "CLM-0401",
          filed_on: "2024-02-01",
          incident_date: "2024-01-21",
          claim_type: "baggage",
          summary: "Delayed suitcase",
          outcome: "approved",
          amount_paid: 125,
        },
      ],
    },
    policy_wording: "## 7. Emergency Medical\nWe pay for necessary treatment.",
  };
  const events: TestEvent[] = [];
  const calls: FetchCall[] = [];
  let run: AgentRun | null = null;
  const startRun = () => {
    run = {
      run_id: "run-1",
      status: "active",
      summary: "",
      items: [],
      attempts: [],
    };
    return jsonResponse(run);
  };
  const getResponses: Partial<Record<string, () => Response>> = {
    "/api/runs/current": () => jsonResponse(run),
    "/api/claims": () => {
      if (failQueue) {
        return new Response("offline", {
          status: 503,
          statusText: "Unavailable",
        });
      }
      return jsonResponse([context.claim]);
    },
    "/api/handlers": () =>
      jsonResponse([
        {
          handler_id: "HND-01",
          name: "Dana Whitfield",
          role: "Senior handler",
          can_approve_over_limit: true,
        },
        {
          handler_id: "HND-02",
          name: "Marcus Oyelaran",
          role: "Claims handler",
          can_approve_over_limit: true,
        },
      ]),
    "/api/agent/instructions": () =>
      jsonResponse({
        claim: "Read the claims manual and policy wording.",
        queue: "Check for eligible claims before finishing.",
      }),
    "/api/claims/CLM-1003": () => jsonResponse(context),
    "/api/claims/CLM-1003/events": () => jsonResponse(events),
  };
  const postResponses: Partial<Record<string, () => Response>> = {
    "/api/runs/capped": startRun,
    "/api/runs/all": startRun,
    "/api/claims/CLM-1003/run": () => {
      context.claim.status = "waiting for sign-off";
      context.claim.decision = decision;
      events.push({
        event_id: 1,
        step: "Coverage assessment",
        detail: "Policy wording reviewed.",
        created_at: "2026-11-06T10:00:00",
      });
      return jsonResponse({
        claim_id: "CLM-1003",
        status: "in progress",
        thread_id: "thread-1",
      });
    },
    "/api/claims/CLM-1003/sign-off": () => {
      context.claim.status = "decided";
      context.claim.signed_off_by = "HND-02";
      return jsonResponse({
        claim_id: "CLM-1003",
        status: "decided",
        signed_off_by: "HND-02",
      });
    },
    "/api/claims/CLM-1003/pay": () => {
      context.claim.paid_amount = 2400;
      return jsonResponse({
        claim_id: "CLM-1003",
        paid_amount: 2400,
        paid: true,
      });
    },
  };
  const fetchMock = vi.fn((input: RequestInfo | URL, options?: RequestInit) => {
    const url = requestUrl(input);
    const method = options?.method ?? "GET";
    calls.push({ url, options });
    const handler = method === "GET" ? getResponses[url] : postResponses[url];
    if (!handler)
      return Promise.reject(new Error(`Unexpected request: ${method} ${url}`));
    return Promise.resolve(handler());
  });
  vi.stubGlobal("fetch", fetchMock);
  return {
    context,
    calls,
    events,
    fetchMock,
    setRun: (next: AgentRun) => {
      run = next;
    },
  };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the queue and the selected claim with its policy, history and documents", async () => {
  setupApi();
  render(<App />);

  expect(
    await screen.findByRole("heading", { name: /Hospital visit abroad/ }),
  ).toBeDefined();
  expect(screen.getByText(/Aiko Tanaka/, { selector: "p" })).toBeDefined();
  expect(
    screen.getByText("I slipped on wet cobblestones and fractured my wrist."),
  ).toBeDefined();
  expect(screen.getByText("Hospital report")).toBeDefined();
  expect(screen.getByText("Delayed suitcase")).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off payout" })).toBeNull();
  expect(
    screen.queryByRole("button", { name: "Record simulated payment" }),
  ).toBeNull();
  expect(
    screen.getByRole("button", { name: "Run UnderCover Agent" }),
  ).toBeDefined();
});

it("runs the agent and displays the decision and progress", async () => {
  const api = setupApi();
  render(<App />);
  await screen.findByText("Run UnderCover Agent");

  fireEvent.click(screen.getByRole("button", { name: "Run UnderCover Agent" }));

  expect(
    await screen.findByRole("button", { name: "Sign off payout" }),
  ).toBeDefined();
  expect(
    screen.queryByRole("button", { name: "Record simulated payment" }),
  ).toBeNull();
  expect(screen.getByText("Section 7: Emergency Medical")).toBeDefined();
  expect(screen.getByText("Policy wording reviewed.")).toBeDefined();
  expect(api.calls.some((call) => call.url.endsWith("/run"))).toBe(true);
});

it("requires handler sign-off before payment and then records simulated payment", async () => {
  const api = setupApi("waiting for sign-off");
  render(<App />);
  await screen.findByRole("button", { name: "Sign off payout" });

  expect(
    screen.queryByRole("button", { name: "Record simulated payment" }),
  ).toBeNull();
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-02" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign off payout" }));
  fireEvent.click(
    await screen.findByRole("button", { name: "Record simulated payment" }),
  );

  expect(await screen.findByText(/Paid \$2,400\.00/)).toBeDefined();
  const signOffCall = api.calls.find((call) => call.url.endsWith("/sign-off"));
  expect(signOffCall?.options?.body).toBe(
    JSON.stringify({ handler_id: "HND-02" }),
  );
});

it("shows the instructions as read-only", async () => {
  setupApi();
  render(<App />);
  await screen.findByText("Run UnderCover Agent");

  fireEvent.click(screen.getByRole("button", { name: "Agent instructions" }));

  expect(
    await screen.findByText("Read the claims manual and policy wording."),
  ).toBeDefined();
  expect(
    screen.getByText("Check for eligible claims before finishing."),
  ).toBeDefined();
  expect(screen.getByText("Instructions cannot be edited here")).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("validates the trial limit and follows the current run to completion", async () => {
  const api = setupApi();
  render(<App />);
  await screen.findByText("Run UnderCover Agent");

  const start = screen.getByRole<HTMLButtonElement>("button", {
    name: "Run capped trial",
  });
  fireEvent.change(screen.getByLabelText("Trial claim limit"), {
    target: { value: "0" },
  });
  expect(start.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Trial claim limit"), {
    target: { value: "3" },
  });
  fireEvent.click(start);
  expect(await screen.findByText("Agent run in progress")).toBeDefined();
  expect(
    api.calls.find(({ url }) => url === "/api/runs/capped")?.options?.body,
  ).toBe(JSON.stringify({ cap: 3 }));
  expect(
    screen.getByRole<HTMLButtonElement>("button", {
      name: "Run UnderCover Agent",
    }).disabled,
  ).toBe(true);

  api.setRun({
    run_id: "run-1",
    status: "active",
    summary: "",
    items: [
      { claim_id: "CLM-1001", state: "to do" },
      { claim_id: "CLM-1002", state: "in progress" },
      { claim_id: "CLM-1003", state: "done" },
      { claim_id: "CLM-1004", state: "left for a handler" },
    ],
    attempts: [],
  });
  const todo = await screen.findByRole("list", { name: "Agent to-do list" });
  expect(todo.textContent).toContain("CLM-1001 · to do");
  expect(todo.textContent).toContain("CLM-1002 · in progress");
  expect(todo.textContent).toContain("CLM-1003 · done");
  expect(todo.textContent).toContain("CLM-1004 · left for a handler");

  api.setRun({
    run_id: "run-1",
    status: "complete",
    summary: "2 decided, 1 left for a handler.",
    items: [{ claim_id: "CLM-1003", state: "left for a handler" }],
    attempts: [
      {
        attempt_id: "attempt-2",
        claim_id: "CLM-1003",
        outcome: "left for a handler",
        detail: "The claim attempt timed out.",
      },
    ],
  });
  expect(
    await screen.findByText(
      "2 decided, 1 left for a handler.",
      {},
      { timeout: 2500 },
    ),
  ).toBeDefined();
  expect(screen.getByText("The claim attempt timed out.")).toBeDefined();
});

it("starts all waiting claims without a cap", async () => {
  const api = setupApi();
  render(<App />);
  await screen.findByText("Run UnderCover Agent");
  fireEvent.click(
    screen.getByRole("button", { name: "Run all waiting claims" }),
  );
  expect(await screen.findByText("Agent run in progress")).toBeDefined();
  expect(
    api.calls.find(({ url }) => url === "/api/runs/all")?.options?.body,
  ).toBeUndefined();
});

it("shows an error when the claims API is unavailable", async () => {
  setupApi("waiting", true);
  render(<App />);

  expect(await screen.findByRole("alert")).toBeDefined();
  expect(screen.getByText("Unavailable")).toBeDefined();
});

it("shows an empty queue when no claims are waiting in the selected filter", async () => {
  setupApi("waiting for sign-off");
  render(<App />);
  await screen.findByRole("heading", { name: /Hospital visit abroad/ });

  fireEvent.click(screen.getByRole("button", { name: /^Waiting$/ }));

  await waitFor(() => {
    expect(screen.getByText("No claims in this view.")).toBeDefined();
  });
});
