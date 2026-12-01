export type QueueStatus =
  | "waiting"
  | "in progress"
  | "waiting for sign-off"
  | "decided"
  | "left for a handler";

export interface AgentRun {
  run_id: string;
  status: "active" | "complete" | "incomplete";
  summary: string;
  items: { claim_id: string; state: string }[];
  attempts: {
    attempt_id: string;
    claim_id: string;
    outcome: string;
    detail: string;
  }[];
}
export type DecisionKind = "approve" | "decline" | "refer";

export interface Decision {
  decision: DecisionKind;
  payout: number;
  calculation: string;
  explanation: string;
  policy_section: string;
}

export interface ClaimItem {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  incident_date: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface Claim {
  claim_id: string;
  customer_id: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  incident_location: string;
  summary: string;
  story: string;
  items: ClaimItem[];
  amount_claimed: number;
  documents: ClaimDocument[];
  status: QueueStatus;
  decision: Decision | null;
  signed_off_by: string | null;
  paid_amount: number | null;
}

export interface ClaimContext {
  claim: Claim;
  policy: {
    policy_id: string;
    plan: string;
    add_ons: string[];
    purchased_on: string;
    trip: {
      destination: string;
      departs_on: string;
      returns_on: string;
    };
    travelers: string[];
  };
  plan: { name: string };
  customer: {
    customer_id: string;
    name: string;
    previous_claims: PreviousClaim[];
  };
  policy_wording: string;
}

export interface ClaimEvent {
  event_id: number;
  step: string;
  detail: string;
  created_at: string;
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

export type QueueFilter = QueueStatus | "all";
