import type { CSSProperties } from "react";
import type { RunStatus } from "@/api/types";

const tone = (c: string) => ({ "--c": c }) as CSSProperties;

const STATUS: Record<RunStatus, { label: string; color: string; hint: string }> = {
  queued: { label: "Pending", color: "var(--info)", hint: "Waiting for a worker" },
  running: { label: "Running", color: "var(--accent)", hint: "A worker is analyzing it now" },
  completed: { label: "Completed", color: "var(--ok)", hint: "Finished" },
  partial: {
    label: "Partial", color: "var(--sev-medium)",
    hint: "Finished, but a scanner or the AI step failed, or some files were skipped",
  },
  failed: { label: "Failed", color: "var(--sev-high)", hint: "The analysis did not finish" },
};

export function StatusTag({ status }: { status: string }) {
  const s = STATUS[status as RunStatus] ?? { label: status, color: "var(--info)", hint: "" };
  return (
    <span className="tag" style={tone(s.color)} title={s.hint}>
      {status === "running" && <span className="pulse size-1.5 rounded-full bg-[var(--c)]" />}
      {s.label}
    </span>
  );
}

const RISK: Record<string, { label: string; color: string }> = {
  critical: { label: "Critical", color: "var(--sev-critical)" },
  high: { label: "High", color: "var(--sev-high)" },
  medium: { label: "Medium", color: "var(--sev-medium)" },
  low: { label: "Low", color: "var(--sev-low)" },
  none: { label: "No risk", color: "var(--ok)" },
  unknown: { label: "Unknown", color: "var(--info)" },
};

export function RiskTag({ level }: { level: string | null | undefined }) {
  if (!level) return <span className="text-muted">—</span>;
  const r = RISK[level] ?? RISK.unknown;
  return (
    <span className="tag" style={tone(r.color)} title={level === "unknown" ? "Part of the PR was not checked" : undefined}>
      {r.label}
    </span>
  );
}

export function SeverityTag({ severity }: { severity: string }) {
  const r = RISK[severity] ?? RISK.unknown;
  return <span className="tag" style={tone(r.color)}>{r.label}</span>;
}

const SOURCES: Record<string, string> = { semgrep: "Semgrep", gitleaks: "Gitleaks", ai: "AI suspicion" };

export function SourceTag({ source, confidence }: { source: string; confidence?: string | null }) {
  const ai = source === "ai";
  return (
    <span className="tag" style={tone(ai ? "var(--accent)" : "var(--info)")}
      title={ai ? "Suggested by the language model. Not confirmed by a scanner." : "Reported by a scanner"}>
      {SOURCES[source] ?? source}
      {ai && confidence ? ` · ${confidence} confidence` : ""}
    </span>
  );
}
