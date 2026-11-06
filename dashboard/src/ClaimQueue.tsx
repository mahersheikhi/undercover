import type { Claim, QueueFilter } from "./types";
import { money } from "./api";
import { STATUS_CLASSES, STATUS_LABELS, STATUS_ORDER } from "./status";

interface ClaimQueueProps {
  readonly claims: Claim[];
  readonly selectedClaimId: string;
  readonly filter: QueueFilter;
  readonly loading: boolean;
  readonly onFilterChange: (filter: QueueFilter) => void;
  readonly onSelect: (claimId: string) => void;
}

interface QueueOverviewProps {
  readonly claims: Claim[];
  readonly filter: QueueFilter;
  readonly counts: Record<QueueFilter, number>;
  readonly onFilterChange: (filter: QueueFilter) => void;
}

export function QueueOverview({
  claims,
  filter,
  counts,
  onFilterChange,
}: QueueOverviewProps) {
  return (
    <section className="status-overview" aria-label="Queue by status">
      <button
        className={`overview-card overview-all ${filter === "all" ? "overview-selected" : ""}`}
        type="button"
        onClick={() => {
          onFilterChange("all");
        }}
      >
        <span className="overview-label">All claims</span>
        <span className="overview-value">{claims.length}</span>
      </button>
      {STATUS_ORDER.map((status) => (
        <button
          className={`overview-card ${STATUS_CLASSES[status]} ${filter === status ? "overview-selected" : ""}`}
          key={status}
          type="button"
          onClick={() => {
            onFilterChange(status);
          }}
        >
          <span className="overview-label">{STATUS_LABELS[status]}</span>
          <span className="overview-value">{counts[status]}</span>
        </button>
      ))}
    </section>
  );
}

export function ClaimQueue({
  claims,
  selectedClaimId,
  filter,
  loading,
  onFilterChange,
  onSelect,
}: ClaimQueueProps) {
  const filteredClaims = claims.filter(
    (claim) => filter === "all" || claim.status === filter,
  );
  return (
    <aside className="queue-panel panel">
      <div className="queue-heading">
        <div>
          <p className="eyebrow">WORK QUEUE</p>
          <h2>Claims</h2>
        </div>
        <span className="queue-count">{filteredClaims.length}</span>
      </div>
      <div className="queue-filter-row" aria-label="Filter claims">
        <button
          className={filter === "all" ? "filter-active" : ""}
          type="button"
          onClick={() => {
            onFilterChange("all");
          }}
        >
          All
        </button>
        <button
          className={filter === "waiting" ? "filter-active" : ""}
          type="button"
          onClick={() => {
            onFilterChange("waiting");
          }}
        >
          Waiting
        </button>
        <button
          className={filter === "waiting for sign-off" ? "filter-active" : ""}
          type="button"
          onClick={() => {
            onFilterChange("waiting for sign-off");
          }}
        >
          Sign-off
        </button>
      </div>
      <div className="claim-list">
        {loading && <p className="empty-state">Loading claims…</p>}
        {!loading && filteredClaims.length === 0 && (
          <p className="empty-state">No claims in this view.</p>
        )}
        {!loading &&
          filteredClaims.map((claim) => (
            <button
              aria-current={
                selectedClaimId === claim.claim_id ? "true" : undefined
              }
              className={`claim-row ${selectedClaimId === claim.claim_id ? "claim-row-selected" : ""}`}
              key={claim.claim_id}
              type="button"
              onClick={() => {
                onSelect(claim.claim_id);
              }}
            >
              <span className="claim-row-top">
                <span className="claim-id">{claim.claim_id}</span>
                <span className={`status-pill ${STATUS_CLASSES[claim.status]}`}>
                  {STATUS_LABELS[claim.status]}
                </span>
              </span>
              <span className="claim-row-summary">{claim.summary}</span>
              <span className="claim-row-bottom">
                <span>{claim.claim_type.replaceAll("_", " ")}</span>
                <span>{money(claim.amount_claimed)}</span>
              </span>
            </button>
          ))}
      </div>
    </aside>
  );
}
