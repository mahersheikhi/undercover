import { AgentRunPanel } from "./AgentRunPanel";
import { ClaimDetails } from "./ClaimDetails";
import { ClaimQueue, QueueOverview } from "./ClaimQueue";
import { InstructionsView } from "./InstructionsView";
import { useClaimsWorkspace } from "./useClaimsWorkspace";
import "./App.css";

export function App() {
  const workspace = useClaimsWorkspace();
  const title =
    workspace.view === "queue"
      ? "Claims, clearly handled."
      : "Agent instructions";
  const copy =
    workspace.view === "queue"
      ? "Review incoming claims, follow the agent's work and make the final call when needed."
      : "Read the instructions for queue runs and individual claim reviews.";

  return (
    <div className="app-frame">
      <header className="topbar">
        <a className="brand" href="#queue" onClick={workspace.showQueue}>
          <span className="brand-mark" aria-hidden="true">
            <span />
          </span>
          <span className="brand-name">UnderCover</span>
        </a>
        <div className="topbar-right">
          <span className="workspace-label">Claims operations</span>
          <button
            className={`nav-button ${workspace.view === "queue" ? "nav-active" : ""}`}
            type="button"
            onClick={workspace.showQueue}
          >
            Claims queue
          </button>
          <button
            className={`nav-button ${workspace.view === "instructions" ? "nav-active" : ""}`}
            type="button"
            onClick={workspace.handleOpenInstructions}
          >
            Agent instructions
          </button>
        </div>
      </header>

      <main className="page-shell">
        <section className="page-intro">
          <div>
            <p className="eyebrow">TRAVEL INSURANCE · CLAIMS DESK</p>
            <h1>{title}</h1>
            <p className="intro-copy">{copy}</p>
          </div>
          <div className="today-card">
            <span className="today-dot" />
            <span>Claims pilot</span>
            <span className="today-divider" />
            <span>{workspace.claims.length} claims in queue</span>
          </div>
        </section>

        {workspace.error && (
          <div className="notice notice-error" role="alert">
            {workspace.error}
          </div>
        )}
        {workspace.view === "instructions" && (
          <InstructionsView
            instructions={workspace.instructions}
            queueInstructions={workspace.queueInstructions}
          />
        )}
        {workspace.view === "queue" && (
          <div className="queue-view">
            <AgentRunPanel
              run={workspace.run}
              disabled={workspace.busy || workspace.run?.status === "active"}
              onRun={workspace.handleRunQueue}
              onSelect={workspace.handleSelectClaim}
            />
            <QueueOverview
              claims={workspace.claims}
              filter={workspace.filter}
              counts={workspace.counts}
              onFilterChange={workspace.handleFilterChange}
            />
            <div className="workspace-grid">
              <ClaimQueue
                claims={workspace.claims}
                selectedClaimId={workspace.selectedClaimId}
                filter={workspace.filter}
                loading={workspace.loading}
                onFilterChange={workspace.handleFilterChange}
                onSelect={workspace.handleSelectClaim}
              />
              <ClaimDetails
                context={workspace.context}
                events={workspace.events}
                handlers={workspace.handlers}
                handlerId={workspace.handlerId}
                busy={workspace.busy}
                agentRunning={workspace.run?.status === "active"}
                onHandlerChange={workspace.handleHandlerChange}
                onRunAgent={workspace.handleRunAgent}
                onSignOff={workspace.handleSignOff}
                onPayment={workspace.handlePayment}
              />
            </div>
          </div>
        )}
        <footer className="footer-note">
          <span>UnderCover Travel Insurance</span>
          <span>Claims pilot · Amounts in US dollars</span>
        </footer>
      </main>
    </div>
  );
}
