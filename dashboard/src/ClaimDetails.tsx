import { formatDate, money } from "./api";
import { ClaimActions } from "./ClaimActions";
import { ClaimContextPanel } from "./ClaimContextPanel";
import { ClaimEvidence } from "./ClaimEvidence";
import { DecisionPanel } from "./DecisionPanel";
import { ProgressActivity } from "./ProgressActivity";
import { STATUS_CLASSES, STATUS_LABELS } from "./status";
import type { ClaimContext, ClaimEvent, Handler } from "./types";

interface ClaimDetailsProps {
  readonly context: ClaimContext | null;
  readonly events: ClaimEvent[];
  readonly handlers: Handler[];
  readonly handlerId: string;
  readonly busy: boolean;
  readonly agentRunning: boolean;
  readonly onHandlerChange: (handlerId: string) => void;
  readonly onRunAgent: () => void;
  readonly onSignOff: () => void;
  readonly onPayment: () => void;
}

export function ClaimDetails({
  context,
  events,
  handlers,
  handlerId,
  busy,
  agentRunning,
  onHandlerChange,
  onRunAgent,
  onSignOff,
  onPayment,
}: ClaimDetailsProps) {
  if (!context) {
    return (
      <section className="detail-panel panel" aria-label="Claim details">
        <div className="empty-detail">
          <span className="empty-icon" aria-hidden="true">
            UC
          </span>
          <h2>Select a claim</h2>
          <p>Choose a claim from the queue to see its details.</p>
        </div>
      </section>
    );
  }

  const { claim } = context;
  return (
    <section className="detail-panel panel" aria-label="Claim details">
      <div className="detail-heading">
        <div className="detail-heading-copy">
          <div className="detail-kicker">
            <span className="claim-id">{claim.claim_id}</span>
            <span className="detail-kicker-dot">·</span>
            <span>Submitted {formatDate(claim.submitted_on)}</span>
          </div>
          <h2>{claim.summary}</h2>
          <p className="detail-subtitle">
            {context.customer.name} · {claim.incident_location}
          </p>
        </div>
        <span
          className={`status-pill status-large ${STATUS_CLASSES[claim.status]}`}
        >
          {STATUS_LABELS[claim.status]}
        </span>
      </div>

      <div className="claim-facts">
        <div>
          <span>Amount claimed</span>
          <strong>{money(claim.amount_claimed)}</strong>
        </div>
        <div>
          <span>Policy</span>
          <strong>{context.policy.policy_id}</strong>
        </div>
        <div>
          <span>Plan</span>
          <strong>{context.plan.name.replace("UnderCover ", "")}</strong>
        </div>
        <div>
          <span>Trip dates</span>
          <strong>
            {formatDate(context.policy.trip.departs_on)} –{" "}
            {formatDate(context.policy.trip.returns_on)}
          </strong>
        </div>
      </div>

      <ClaimActions
        claim={claim}
        handlers={handlers}
        handlerId={handlerId}
        busy={busy}
        agentRunning={agentRunning}
        onHandlerChange={onHandlerChange}
        onRunAgent={onRunAgent}
        onSignOff={onSignOff}
        onPayment={onPayment}
      />

      {claim.decision && <DecisionPanel decision={claim.decision} />}

      <div className="detail-columns">
        <ClaimEvidence claim={claim} />
        <ClaimContextPanel context={context} />
      </div>
      <ProgressActivity events={events} />
    </section>
  );
}
