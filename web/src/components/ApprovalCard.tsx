import { useState } from "react";
import { Loader2, Hand } from "lucide-react";
import { Approval, preview } from "../api";
import { Markdown } from "./Markdown";

export function ApprovalCard({
  approval,
  busy,
  onResolve,
}: {
  approval: Approval;
  busy?: boolean;
  onResolve: (id: string, action: string, extra?: Record<string, string>) => void;
}) {
  const [modify, setModify] = useState("");
  const [showModify, setShowModify] = useState(false);

  return (
    <div className="approval-card">
      <div className="approval-card-head">
        <Hand size={16} /> <strong>Elio needs your OK</strong>
      </div>
      <p className="approval-reason">{approval.reason}</p>
      {approval.proposed_action.trim().startsWith("{")
        ? <pre className="approval-body">{preview(approval.proposed_action, 900)}</pre>
        : <div className="approval-body"><Markdown>{approval.proposed_action}</Markdown></div>}
      {showModify && (
        <textarea
          aria-label="Your changes"
          value={modify}
          onChange={(e) => setModify(e.target.value)}
          rows={5}
        />
      )}
      <div className="actions">
        <button
          className="btn btn-primary"
          disabled={busy}
          type="button"
          onClick={() => onResolve(approval.id, "approve")}
        >
          {busy ? <Loader2 size={14} className="spin" /> : null}
          Approve
        </button>
        <button
          className="btn btn-secondary"
          disabled={busy}
          type="button"
          onClick={() => {
            if (!showModify) {
              setShowModify(true);
              setModify(approval.proposed_action || "");
              return;
            }
            onResolve(approval.id, "modify", { modified_action: modify });
          }}
        >
          {showModify ? "Use my version" : "Change it"}
        </button>
        <button
          className="btn btn-ghost"
          disabled={busy}
          type="button"
          onClick={() => onResolve(approval.id, "reject")}
        >
          Decline
        </button>
      </div>
    </div>
  );
}
