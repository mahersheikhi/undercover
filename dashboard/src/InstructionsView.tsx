interface InstructionsViewProps {
  readonly instructions: string;
}

export function InstructionsView({ instructions }: InstructionsViewProps) {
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
      <pre>{instructions}</pre>
    </section>
  );
}
