import { ArrowLeft, ExternalLink } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { useRun, useRuns } from "@/api/hooks";
import type { AiRecord, FindingOut, RunDetail as Run } from "@/api/types";
import { RiskTag, SeverityTag, StatusTag } from "@/components/badges";
import { effectiveSeverity, FindingCard } from "@/components/finding-card";
import { FindingCounts } from "@/components/pr-ref";
import { EmptyState, ErrorState, LoadingRows, PageHeader } from "@/components/states";
import { Card, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { dateTime, duration, shortSha, timeAgo } from "@/lib/format";
import { cn } from "@/lib/utils";

const GROUPS = ["critical", "high", "medium", "low"] as const;
const SOURCES = [{ v: "", label: "All" }, { v: "semgrep", label: "Semgrep" }, { v: "gitleaks", label: "Gitleaks" }, { v: "ai", label: "AI" }];

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return <div><dt className="text-xs text-muted">{label}</dt><dd className="mt-0.5 text-sm">{children}</dd></div>;
}

function Findings({ run }: { run: Run }) {
  const [source, setSource] = useState("");
  const [showOld, setShowOld] = useState(false);
  const all = run.all_findings;
  const old = all.filter((f) => !f.counted).length;
  const visible = all.filter((f) => (showOld || f.counted) && (!source || f.source === source));
  const total = (s: string) => all.filter((f) => (showOld || f.counted) && (!s || f.source === s)).length;

  return (
    <Card className="mt-4">
      <CardHeader title="Findings" note="Scanner findings are confirmed by the tool. AI findings are suspicions."
        action={old > 0 ? (
          <label className="flex cursor-pointer items-center gap-2 text-xs text-muted">
            <input type="checkbox" checked={showOld} onChange={(e) => setShowOld(e.target.checked)} />
            Include {old} on unchanged lines
          </label>
        ) : undefined} />
      <div role="tablist" aria-label="Filter by source" className="flex flex-wrap gap-1 border-b border-line px-3 py-2">
        {SOURCES.map((s) => (
          <button key={s.label} role="tab" aria-selected={source === s.v} onClick={() => setSource(s.v)}
            className={cn("cursor-pointer rounded-md px-2.5 py-1 text-sm text-muted hover:bg-subtle hover:text-fg",
              source === s.v && "bg-subtle font-medium text-fg")}>
            {s.label} <span className="tabular-nums text-xs">{total(s.v)}</span>
          </button>
        ))}
      </div>
      {visible.length === 0 ? (
        <EmptyState title={all.length === 0 ? "No findings" : "Nothing to show"}>
          {run.status === "queued" || run.status === "running" ? "The analysis hasn't finished yet."
            : all.length === 0 ? "The scanners and AI review reported nothing for this pull request."
            : "Change the filters above to see other findings."}
        </EmptyState>
      ) : GROUPS.map((g) => {
        const rows: FindingOut[] = visible.filter((f) => effectiveSeverity(f) === g);
        if (!rows.length) return null;
        return (
          <section key={g} aria-label={`${g} findings`}>
            <div className="flex items-center gap-2 border-b border-line bg-subtle/50 px-4 py-1.5 text-xs font-medium">
              <SeverityTag severity={g} /><span className="text-muted">{rows.length}</span>
            </div>
            <div className="divide-y divide-line">{rows.map((f) => <FindingCard key={f.id} finding={f} />)}</div>
          </section>
        );
      })}
    </Card>
  );
}

function Pipeline({ run }: { run: Run }) {
  const ai = run.ai as unknown as AiRecord;
  const aiLine = ai.status === "ok"
    ? `${ai.model} · ${(ai.tokens_in ?? 0) + (ai.tokens_out ?? 0)} tokens · ${((ai.latency_ms ?? 0) / 1000).toFixed(1)}s${ai.cost_usd != null ? ` · $${ai.cost_usd}` : ""}`
    : ai.status === "disabled" ? "Off"
    : ai.status === "skipped" ? `Skipped: ${ai.reason ?? "secret scan did not finish"}`
    : `Failed: ${ai.reason ?? "unknown"}`;
  return (
    <Card className="mt-4">
      <CardHeader title="How this was analyzed" />
      <dl className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3">
        <Fact label="Scanners">
          {run.scanners.length === 0 ? "—" : (
            <ul className="space-y-0.5">
              {run.scanners.map((s) => (
                <li key={s.scanner}><span className="capitalize">{s.scanner}</span>: {s.status === "ok" ? `${s.finding_count} ${s.finding_count === 1 ? "finding" : "findings"}` : <span className="text-high">{s.status}</span>}</li>
              ))}
            </ul>
          )}
        </Fact>
        <Fact label="AI review">{aiLine}{ai.rejected ? <span className="text-muted"> · {ai.rejected} unsupported claim(s) discarded</span> : null}</Fact>
        <Fact label="GitHub comments">
          {run.publish_status === "published" ? "Posted" : run.publish_status === "pending" ? "Waiting to post"
            : run.publish_status === "failed" ? <span className="text-high">Failed: {run.publish_error}</span> : "Not posted"}
        </Fact>
        <Fact label="Files">{run.files_scanned} scanned{run.skipped_files.length ? `, ${run.skipped_files.length} skipped` : ""}</Fact>
        <Fact label="Started">{dateTime(run.started_at ?? run.created_at)}</Fact>
        <Fact label="Duration">{duration(run.started_at ?? run.created_at, run.finished_at)}</Fact>
      </dl>
      {(run.skipped_files.length > 0 || Object.keys(run.changed_symbols).length > 0) && (
        <div className="space-y-2 border-t border-line px-4 py-3 text-sm">
          {Object.keys(run.changed_symbols).length > 0 && (
            <details>
              <summary className="cursor-pointer text-muted">Changed functions and classes</summary>
              <ul className="mt-2 space-y-1">
                {Object.entries(run.changed_symbols).map(([file, names]) => (
                  <li key={file}><code className="text-xs">{file}</code>: {names.join(", ")}</li>
                ))}
              </ul>
            </details>
          )}
          {run.skipped_files.length > 0 && (
            <details>
              <summary className="cursor-pointer text-muted">Files not scanned ({run.skipped_files.length})</summary>
              <ul className="mt-2 space-y-1">
                {run.skipped_files.map((s) => <li key={s.path}><code className="text-xs">{s.path}</code>: {s.reason.replaceAll("_", " ")}</li>)}
              </ul>
            </details>
          )}
        </div>
      )}
    </Card>
  );
}

function History({ run }: { run: Run }) {
  const { data } = useRuns({ pullRequestId: run.pull_request_id, offset: 0, limit: 25 });
  if (!data || data.total < 2) return null;
  return (
    <Card className="mt-4">
      <CardHeader title="History for this pull request" note="One analysis per pushed commit." />
      <Table>
        <thead><tr><Th>Run</Th><Th>Commit</Th><Th>Status</Th><Th>Risk</Th><Th>Findings</Th><Th>Started</Th></tr></thead>
        <tbody>
          {data.items.map((r) => (
            <Tr key={r.id} className={r.id === run.id ? "bg-subtle/60" : undefined}>
              <Td>{r.id === run.id ? <span className="font-medium">#{r.id} (this one)</span> : <Link to={`/runs/${r.id}`} className="hover:underline">#{r.id}</Link>}</Td>
              <Td><code className="text-xs text-muted">{shortSha(r.head_sha)}</code></Td>
              <Td><StatusTag status={r.status} /></Td>
              <Td><RiskTag level={r.risk_level} /></Td>
              <Td><FindingCounts run={r} /></Td>
              <Td className="whitespace-nowrap text-muted">{timeAgo(r.created_at)}</Td>
            </Tr>
          ))}
        </tbody>
      </Table>
    </Card>
  );
}

export default function RunDetail() {
  const id = Number(useParams().id);
  const { data: run, error, isLoading, refetch } = useRun(id);
  const back = <Link to="/analysis" className="mb-4 inline-flex items-center gap-1 text-sm text-muted hover:text-fg"><ArrowLeft className="size-3.5" aria-hidden /> Analysis</Link>;

  if (error) return <>{back}<Card><ErrorState error={error} retry={() => refetch()} /></Card></>;
  if (isLoading || !run) return <>{back}<Skeleton className="mb-6 h-14 w-2/3" /><Card><LoadingRows rows={6} /></Card></>;

  return (
    <>
      {back}
      <PageHeader title={run.pull_request_title}
        subtitle={<>{run.repository} #{run.pull_request_number} · commit <code>{shortSha(run.head_sha)}</code> · {timeAgo(run.created_at)}</>}
        actions={
          <a href={run.pull_request_url} target="_blank" rel="noreferrer noopener"
            className="inline-flex h-9 items-center gap-2 rounded-md border border-line bg-panel px-3 text-sm hover:bg-subtle">
            View on GitHub <ExternalLink className="size-3.5" aria-hidden />
          </a>
        } />

      <div className="flex flex-wrap items-center gap-3">
        <StatusTag status={run.status} /><span className="text-sm text-muted">Risk</span><RiskTag level={run.risk_level} />
        <span className="text-sm text-muted">Findings on changed lines</span><FindingCounts run={run} />
      </div>

      {(run.status === "queued" || run.status === "running") && (
        <p role="status" className="mt-4 rounded-md border border-line bg-subtle px-3 py-2 text-sm">
          {run.status === "queued" ? "Waiting for a worker to pick this up." : "Analysis in progress."} This page updates by itself.
        </p>
      )}
      {run.status === "failed" && (
        <p role="alert" className="mt-4 rounded-md border border-high/40 bg-high/10 px-3 py-2 text-sm">
          The analysis did not finish{run.error ? `: ${run.error}` : "."} If it was a temporary problem, pushing a new commit starts a fresh analysis.
        </p>
      )}
      {run.status === "partial" && (
        <p className="mt-4 rounded-md border border-medium/40 bg-medium/10 px-3 py-2 text-sm">
          Finished with gaps: a scanner or the AI step failed, or some files were skipped. See below.
        </p>
      )}

      <Findings run={run} />
      <Pipeline run={run} />
      <History run={run} />
    </>
  );
}
