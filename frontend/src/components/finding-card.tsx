import { ExternalLink } from "lucide-react";
import type { FindingOut } from "@/api/types";
import { SeverityTag, SourceTag } from "./badges";

/** Secrets are critical by definition; everything else keeps the severity the backend stored. */
export const effectiveSeverity = (f: Pick<FindingOut, "source" | "severity">) =>
  f.source === "gitleaks" ? "critical" : f.severity;

export function FindingCard({ finding: f }: { finding: FindingOut }) {
  const ai = f.source === "ai";
  return (
    <article className="px-4 py-3.5">
      <div className="flex flex-wrap items-center gap-2">
        <SeverityTag severity={effectiveSeverity(f)} />
        <SourceTag source={f.source} confidence={f.confidence} />
        <code className="text-xs text-muted">{f.rule_id}</code>
        {!f.counted && <span className="text-xs text-muted">on a line this PR didn't change</span>}
      </div>
      <p className="mt-2 font-medium">{f.message}</p>
      <a href={f.github_url} target="_blank" rel="noreferrer noopener"
        className="mt-1 inline-flex max-w-full items-center gap-1 text-sm text-muted hover:text-fg">
        <code className="truncate">{f.file_path}:{f.line}{f.end_line > f.line ? `–${f.end_line}` : ""}</code>
        <ExternalLink className="size-3 shrink-0" aria-label="Open on GitHub" />
      </a>
      {ai && f.evidence && (
        <pre className="mt-3 overflow-x-auto rounded-md border border-line bg-subtle px-3 py-2 font-mono text-xs">{f.evidence}</pre>
      )}
      {ai && (f.impact || f.suggestion) && (
        <dl className="mt-3 space-y-2 text-sm">
          {f.impact && <div><dt className="text-xs font-medium text-muted">Impact</dt><dd>{f.impact}</dd></div>}
          {f.suggestion && <div><dt className="text-xs font-medium text-muted">Suggested fix</dt><dd>{f.suggestion}</dd></div>}
        </dl>
      )}
    </article>
  );
}
