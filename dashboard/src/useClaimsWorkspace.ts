import { useCallback, useEffect, useMemo, useState } from "react";
import { request } from "./api";
import { useAgentRun } from "./useAgentRun";
import type {
  Claim,
  ClaimContext,
  ClaimEvent,
  Handler,
  QueueFilter,
} from "./types";

export type WorkspaceView = "queue" | "instructions";

type QueueCounts = Record<QueueFilter, number>;

function queueCounts(claims: Claim[]): QueueCounts {
  return {
    all: claims.length,
    waiting: claims.filter((claim) => claim.status === "waiting").length,
    "in progress": claims.filter((claim) => claim.status === "in progress")
      .length,
    "waiting for sign-off": claims.filter(
      (claim) => claim.status === "waiting for sign-off",
    ).length,
    decided: claims.filter((claim) => claim.status === "decided").length,
    "left for a handler": claims.filter(
      (claim) => claim.status === "left for a handler",
    ).length,
  };
}

function errorMessage(cause: unknown, fallback: string): string {
  return cause instanceof Error ? cause.message : fallback;
}

export function useClaimsWorkspace() {
  const [claims, setClaims] = useState<Claim[]>([]);
  const [selectedClaimId, setSelectedClaimId] = useState("");
  const [context, setContext] = useState<ClaimContext | null>(null);
  const [events, setEvents] = useState<ClaimEvent[]>([]);
  const [handlers, setHandlers] = useState<Handler[]>([]);
  const [handlerId, setHandlerId] = useState("");
  const [instructions, setInstructions] = useState("");
  const [queueInstructions, setQueueInstructions] = useState("");
  const [view, setView] = useState<WorkspaceView>("queue");
  const [filter, setFilter] = useState<QueueFilter>("all");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refreshSelected = useCallback(async () => {
    if (!selectedClaimId) return;
    const [queue, claimContext, progress] = await Promise.all([
      request<Claim[]>("/api/claims"),
      request<ClaimContext>(`/api/claims/${selectedClaimId}`),
      request<ClaimEvent[]>(`/api/claims/${selectedClaimId}/events`),
    ]);
    setClaims(queue);
    setContext(claimContext);
    setEvents(progress);
  }, [selectedClaimId]);

  const { run, loadRun } = useAgentRun(
    context?.claim.status === "in progress",
    refreshSelected,
    setError,
  );

  useEffect(() => {
    let active = true;
    async function loadInitialData() {
      try {
        const [queue, availableHandlers] = await Promise.all([
          request<Claim[]>("/api/claims"),
          request<Handler[]>("/api/handlers"),
        ]);
        if (!active) return;
        setClaims(queue);
        setHandlers(availableHandlers);
        setHandlerId(availableHandlers[0]?.handler_id ?? "");
        setSelectedClaimId(queue[0]?.claim_id ?? "");
      } catch (cause) {
        if (active) setError(errorMessage(cause, "Unable to load claims."));
      } finally {
        if (active) setLoading(false);
      }
    }
    void loadInitialData();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    async function loadClaim() {
      if (!selectedClaimId) {
        setContext(null);
        setEvents([]);
        return;
      }
      try {
        const [claimContext, progress] = await Promise.all([
          request<ClaimContext>(`/api/claims/${selectedClaimId}`),
          request<ClaimEvent[]>(`/api/claims/${selectedClaimId}/events`),
        ]);
        if (active) {
          setContext(claimContext);
          setEvents(progress);
        }
      } catch (cause) {
        if (active) setError(errorMessage(cause, "Unable to load claim."));
      }
    }
    void loadClaim();
    return () => {
      active = false;
    };
  }, [selectedClaimId]);

  const counts = useMemo(() => queueCounts(claims), [claims]);

  async function performAction(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
      await refreshSelected();
    } catch (cause) {
      setError(errorMessage(cause, "The claim action could not be completed."));
    } finally {
      setBusy(false);
    }
  }

  function handleRunAgent(): void {
    if (!selectedClaimId || run?.status === "active") return;
    void performAction(async () => {
      await request(`/api/claims/${selectedClaimId}/run`, { method: "POST" });
      await loadRun();
    });
  }

  function handleRunQueue(cap: number | null): void {
    void performAction(async () => {
      const options =
        cap === null
          ? {}
          : {
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ cap }),
            };
      await request(cap === null ? "/api/runs/all" : "/api/runs/capped", {
        method: "POST",
        ...options,
      });
      await loadRun();
    });
  }

  function handleSignOff(): void {
    if (!selectedClaimId || !handlerId) return;
    void performAction(async () => {
      await request(`/api/claims/${selectedClaimId}/sign-off`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ handler_id: handlerId }),
      });
    });
  }

  function handlePayment(): void {
    if (!selectedClaimId || !context?.claim.decision) return;
    void performAction(async () => {
      await request(`/api/claims/${selectedClaimId}/pay`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ amount: context.claim.decision?.payout }),
      });
    });
  }

  async function loadInstructions() {
    setError("");
    try {
      const result = await request<{
        instructions: string;
        claim?: string;
        queue?: string;
      }>("/api/agent/instructions");
      setInstructions(result.claim ?? result.instructions);
      setQueueInstructions(result.queue ?? "");
      setView("instructions");
    } catch (cause) {
      setError(errorMessage(cause, "Unable to load instructions."));
    }
  }

  function handleOpenInstructions(): void {
    void loadInstructions();
  }

  function showQueue(): void {
    setView("queue");
  }

  function handleSelectClaim(claimId: string): void {
    setSelectedClaimId(claimId);
    setView("queue");
  }

  function handleFilterChange(nextFilter: QueueFilter): void {
    setFilter(nextFilter);
  }

  function handleHandlerChange(nextHandlerId: string): void {
    setHandlerId(nextHandlerId);
  }

  return {
    claims,
    selectedClaimId,
    context,
    events,
    handlers,
    handlerId,
    instructions,
    queueInstructions,
    run,
    view,
    filter,
    busy,
    loading,
    error,
    counts,
    handleRunAgent,
    handleRunQueue,
    handleSignOff,
    handlePayment,
    handleOpenInstructions,
    showQueue,
    handleSelectClaim,
    handleFilterChange,
    handleHandlerChange,
  };
}
