import { money } from "./api";
import type { Claim } from "./types";

interface ClaimEvidenceProps {
  readonly claim: Claim;
}

export function ClaimEvidence({ claim }: ClaimEvidenceProps) {
  return (
    <div className="detail-main-column">
      <section className="content-section">
        <div className="section-heading">
          <span className="section-number">01</span>
          <h3>What happened</h3>
        </div>
        <p className="claim-story">{claim.story}</p>
      </section>
      <section className="content-section">
        <div className="section-heading">
          <span className="section-number">02</span>
          <h3>Claimed expenses</h3>
        </div>
        <div className="items-table">
          {claim.items.map((item, index) => (
            <div
              className="item-row"
              key={`${item.description}-${String(index)}`}
            >
              <span>
                {item.description}
                <small>{item.category.replaceAll("_", " ")}</small>
              </span>
              <strong>{money(item.amount)}</strong>
            </div>
          ))}
          <div className="items-total">
            <span>Total requested</span>
            <strong>{money(claim.amount_claimed)}</strong>
          </div>
        </div>
      </section>
      <section className="content-section">
        <div className="section-heading">
          <span className="section-number">03</span>
          <h3>Supporting documents</h3>
        </div>
        <div className="document-list">
          {claim.documents.map((document) => (
            <details className="document-card" key={document.name}>
              <summary>
                <span className="document-icon">DOC</span>
                <span>
                  {document.name}
                  <small>{document.type.replaceAll("_", " ")}</small>
                </span>
                <span className="chevron">⌄</span>
              </summary>
              <p>{document.content}</p>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}
