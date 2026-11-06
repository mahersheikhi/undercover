import type { QueueStatus } from "./types";

export const STATUS_ORDER: QueueStatus[] = [
  "waiting",
  "in progress",
  "waiting for sign-off",
  "decided",
];

export const STATUS_LABELS: Record<QueueStatus, string> = {
  waiting: "Waiting",
  "in progress": "In progress",
  "waiting for sign-off": "Waiting for sign-off",
  decided: "Decided",
};

export const STATUS_CLASSES: Record<QueueStatus, string> = {
  waiting: "status-waiting",
  "in progress": "status-progress",
  "waiting for sign-off": "status-signoff",
  decided: "status-decided",
};
