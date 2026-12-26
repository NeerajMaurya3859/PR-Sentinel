import { Link } from "react-router-dom";
import type { RunSummary } from "@/api/types";

export const FindingCounts = ({ run }: { run: Pick<RunSummary, "findings"> }) => {
  const { high, medium, low } = run.findings;
  if (!high && !medium && !low) return <span className="text-muted">0</span>;
  return (
    <span className="tabular-nums" title="High, medium, low">
      <span className="text-high">{high}</span><span className="text-muted"> / </span>
      <span className="text-medium">{medium}</span><span className="text-muted"> / </span>
      <span className="text-low">{low}</span>
    </span>
  );
};

export const PrLink = ({ runId, repo, number, title }: { runId: number; repo: string; number: number; title: string }) => (
  <div className="min-w-0 max-w-[26rem]">
    <Link to={`/runs/${runId}`} className="block truncate font-medium hover:underline">{title}</Link>
    <div className="truncate text-xs text-muted">{repo} #{number}</div>
  </div>
);
