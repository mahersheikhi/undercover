interface InstructionsViewProps {
  readonly instructions: string;
  readonly queueInstructions: string;
}

export function InstructionsView({
  instructions,
  queueInstructions,
}: InstructionsViewProps) {
  return (
    <section className="instructions-panel">
      <div className="panel-title-row">
        <div>
          <p className="eyebrow">READ ONLY</p>
          <h2>UnderCover Agent</h2>
        </div>
        <span className="readonly-pill">
          Instructions cannot be edited here
        </span>
      </div>
      <h3>Queue agent</h3>
      <pre>{queueInstructions}</pre>
      <h3>Claim agent</h3>
      <pre>{instructions}</pre>
    </section>
  );
}
