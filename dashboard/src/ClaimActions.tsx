import type { Handler, Claim } from "./types";
import { money } from "./api";

interface ClaimActionsProps {
  readonly claim: Claim;
  readonly handlers: Handler[];
  readonly handlerId: string;
  readonly busy: boolean;
  readonly agentRunning: boolean;
  readonly onHandlerChange: (handlerId: string) => void;
  readonly onRunAgent: () => void;
  readonly onSignOff: () => void;
  readonly onPayment: () => void;
}

export function ClaimActions({
  claim,
  handlers,
  handlerId,
  busy,
  agentRunning,
  onHandlerChange,
  onRunAgent,
  onSignOff,
  onPayment,
}: ClaimActionsProps) {
  const canPay =
    claim.decision?.decision === "approve" &&
    claim.status === "decided" &&
    claim.paid_amount === null;

  return (
    <div className="action-strip">
      {claim.status === "waiting" && (
        <button
          className="primary-button"
          type="button"
          disabled={busy || agentRunning}
          onClick={onRunAgent}
        >
          <span className="sparkle" aria-hidden="true" />
          {busy ? "Starting review..." : "Run UnderCover Agent"}
        </button>
      )}
      {claim.status === "in progress" && (
        <span className="work-indicator">
          <span className="pulse-dot" /> Agent is reviewing this claim
        </span>
      )}
      {claim.status === "waiting for sign-off" && (
        <>
          <label className="handler-select-label" htmlFor="handler-select">
            Handler
          </label>
          <select
            id="handler-select"
            value={handlerId}
            onChange={(event) => {
              onHandlerChange(event.target.value);
            }}
          >
            {handlers
              .filter((handler) => handler.can_approve_over_limit)
              .map((handler) => (
                <option key={handler.handler_id} value={handler.handler_id}>
                  {handler.name}
                </option>
              ))}
          </select>
          <button
            className="primary-button"
            type="button"
            disabled={busy || !handlerId}
            onClick={onSignOff}
          >
            {busy ? "Saving sign-off..." : "Sign off payout"}
          </button>
        </>
      )}
      {canPay && (
        <button
          className="secondary-button"
          type="button"
          disabled={busy}
          onClick={onPayment}
        >
          {busy ? "Recording..." : "Record simulated payment"}
        </button>
      )}
      {claim.paid_amount !== null && (
        <span className="paid-label">
          Paid {money(claim.paid_amount)} · simulated
        </span>
      )}
      {claim.status === "waiting for sign-off" && (
        <span className="gate-note">
          Payment is held until a handler signs off.
        </span>
      )}
    </div>
  );
}
