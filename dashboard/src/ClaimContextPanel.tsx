import { formatDate, money } from "./api";
import type { ClaimContext } from "./types";

interface ClaimContextPanelProps {
  readonly context: ClaimContext;
}

export function ClaimContextPanel({ context }: ClaimContextPanelProps) {
  return (
    <aside className="detail-side-column">
      <section className="side-card">
        <div className="section-heading">
          <span className="section-number">04</span>
          <h3>Policy and cover</h3>
        </div>
        <p className="side-strong">{context.plan.name}</p>
        <p>{context.policy.trip.destination}</p>
        <div className="side-meta">
          <span>Purchased</span>
          <strong>{formatDate(context.policy.purchased_on)}</strong>
        </div>
        <div className="side-meta">
          <span>Travelers</span>
          <strong>{context.policy.travelers.join(", ")}</strong>
        </div>
        {context.policy.add_ons.length > 0 && (
          <div className="addon-list">
            {context.policy.add_ons.map((addon) => (
              <span key={addon}>{addon.replaceAll("_", " ")}</span>
            ))}
          </div>
        )}
        <details className="wording-details">
          <summary>Read policy wording</summary>
          <pre>{context.policy_wording}</pre>
        </details>
      </section>
      <section className="side-card history-card">
        <div className="section-heading">
          <span className="section-number">05</span>
          <h3>Claim history</h3>
        </div>
        {context.customer.previous_claims.length === 0 && (
          <p className="muted-copy">No previous claims on record.</p>
        )}
        {context.customer.previous_claims.length > 0 && (
          <div className="history-list">
            {context.customer.previous_claims.map((previousClaim) => (
              <article className="history-entry" key={previousClaim.claim_id}>
                <span>
                  {previousClaim.claim_id} ·{" "}
                  {formatDate(previousClaim.incident_date)}
                </span>
                <strong>{previousClaim.summary}</strong>
                <small>
                  {previousClaim.outcome} · {money(previousClaim.amount_paid)}
                </small>
              </article>
            ))}
          </div>
        )}
      </section>
    </aside>
  );
}
