import type { ClaimEvent } from "./types";

interface ProgressActivityProps {
  readonly events: ClaimEvent[];
}

export function ProgressActivity({ events }: ProgressActivityProps) {
  return (
    <section className="progress-section">
      <div className="section-heading">
        <span className="section-number">06</span>
        <h3>Agent activity</h3>
        <span className="event-count">{events.length} steps</span>
      </div>
      {events.length === 0 && (
        <p className="muted-copy">The agent has not started this claim.</p>
      )}
      {events.length > 0 && (
        <ol className="event-list">
          {events.map((event) => (
            <li key={event.event_id}>
              <span className="event-marker" />
              <div>
                <strong>{event.step}</strong>
                <p>{event.detail}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
