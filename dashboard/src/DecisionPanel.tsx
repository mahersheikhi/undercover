import { money } from "./api";
import type { Decision } from "./types";

interface DecisionPanelProps {
  readonly decision: Decision;
}

export function DecisionPanel({ decision }: DecisionPanelProps) {
  return (
    <section className={`decision-card decision-${decision.decision}`}>
      <div className="decision-heading">
        <div>
          <p className="eyebrow">UNDERCOVER AGENT DECISION</p>
          <h3>{decision.decision.toUpperCase()}</h3>
        </div>
        {decision.decision === "approve" && (
          <strong className="decision-payout">{money(decision.payout)}</strong>
        )}
      </div>
      <p>{decision.explanation}</p>
      <div className="decision-citation">
        <span>Policy basis</span>
        <strong>{decision.policy_section}</strong>
      </div>
      <div className="calculation-row">
        <span>Calculation</span>
        <span>{decision.calculation}</span>
      </div>
    </section>
  );
}
