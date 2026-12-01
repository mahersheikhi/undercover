import { useState } from "react";
import type { AgentRun } from "./types";

interface AgentRunPanelProps {
  readonly run: AgentRun | null;
  readonly disabled: boolean;
  readonly onRun: (cap: number | null) => void;
  readonly onSelect: (claimId: string) => void;
}

export function AgentRunPanel({
  run,
  disabled,
  onRun,
  onSelect,
}: AgentRunPanelProps) {
  const [cap, setCap] = useState("5");
  return (
    <section className="instructions-panel" aria-label="Queue agent run">
      <h2>Queue agent run</h2>
      <form
        className="action-strip"
        onSubmit={(event) => {
          event.preventDefault();
          onRun(Number(cap));
        }}
      >
        <button
          className="primary-button"
          type="button"
          disabled={disabled}
          onClick={() => {
            onRun(null);
          }}
        >
          Run all waiting claims
        </button>
        <label htmlFor="trial-cap">Trial claim limit</label>
        <input
          id="trial-cap"
          type="number"
          min="1"
          step="1"
          required
          value={cap}
          onChange={(event) => {
            setCap(event.target.value);
          }}
        />
        <button
          className="secondary-button"
          type="submit"
          disabled={
            disabled || !Number.isSafeInteger(Number(cap)) || Number(cap) < 1
          }
        >
          Run capped trial
        </button>
      </form>
      {run && (
        <>
          <p role="status">
            {run.status === "active" ? "Agent run in progress" : run.summary}
          </p>
          {run.status === "incomplete" && (
            <p>Run incomplete. Some claims still need review.</p>
          )}
          {run.items.length > 0 && (
            <ol aria-label="Agent to-do list">
              {run.items.map((item) => (
                <li key={item.claim_id}>
                  <button
                    className="nav-button"
                    type="button"
                    onClick={() => {
                      onSelect(item.claim_id);
                    }}
                  >
                    {item.claim_id}
                  </button>
                  {" · "}
                  {item.state}
                  {run.attempts
                    .filter(
                      (attempt) =>
                        attempt.claim_id === item.claim_id && attempt.detail,
                    )
                    .map((attempt) => (
                      <p key={attempt.attempt_id}>{attempt.detail}</p>
                    ))}
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </section>
  );
}
