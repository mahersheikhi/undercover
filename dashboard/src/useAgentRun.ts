import { useEffect, useState } from "react";
import { request } from "./api";
import type { AgentRun } from "./types";

export function useAgentRun(
  claimInProgress: boolean,
  refreshSelected: () => Promise<void>,
  setError: (message: string) => void,
) {
  const [run, setRun] = useState<AgentRun | null>(null);
  const runActive = run?.status === "active";
  useEffect(() => {
    let active = true;
    async function refreshRun() {
      try {
        const latest = await request<AgentRun | null>("/api/runs/current");
        if (!active) return;
        setRun(latest);
        if (latest?.status === "active" || runActive || claimInProgress) {
          await refreshSelected();
        }
      } catch (cause) {
        if (active) {
          setError(
            cause instanceof Error
              ? cause.message
              : "Unable to refresh agent run.",
          );
        }
      }
    }
    void refreshRun();
    const timer = window.setInterval(() => {
      void refreshRun();
    }, 1000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [claimInProgress, refreshSelected, runActive, setError]);

  async function loadRun() {
    setRun(await request<AgentRun | null>("/api/runs/current"));
  }
  return { run, loadRun };
}
