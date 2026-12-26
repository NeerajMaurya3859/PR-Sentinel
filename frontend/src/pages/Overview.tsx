import { Link } from "react-router-dom";
import { useOverview } from "@/api/hooks";
import { StatusTag, RiskTag } from "@/components/badges";
import { BarList, DayBars, FindingBars, SplitBar } from "@/components/charts";
import { FindingCounts, PrLink } from "@/components/pr-ref";
import { EmptyState, ErrorState, LoadingRows, PageHeader } from "@/components/states";
import { Card, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { timeAgo } from "@/lib/format";

function Stat({ label, value, note, to }: { label: string; value: number | string; note?: string; to?: string }) {
  const body = (
    <Card className="px-4 py-3">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
      {note && <div className="mt-0.5 text-xs text-muted">{note}</div>}
    </Card>
  );
  return to ? <Link to={to} className="block rounded-lg hover:[&>div]:bg-subtle/60">{body}</Link> : body;
}

function Severity({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <Card role="group" aria-label={`${label} findings`} className="border-l-4 px-4 py-3" style={{ borderLeftColor: color }}>
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
    </Card>
  );
}

export default function Overview() {
  const { data, error, isLoading, refetch } = useOverview();

  if (error) return <><PageHeader title="Overview" /><Card><ErrorState error={error} retry={() => refetch()} /></Card></>;
  if (isLoading || !data) {
    return (
      <>
        <PageHeader title="Overview" />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-20" />)}</div>
        <Card className="mt-6"><LoadingRows /></Card>
      </>
    );
  }

  const critical = data.exposed_secrets;
  const high = data.findings.high - critical; // secrets are stored as high; shown separately as critical
  const inProgress = (data.run_statuses.queued ?? 0) + (data.run_statuses.running ?? 0);
  const risk = (k: string) => data.pr_risk_levels[k] ?? 0;
  const source = (k: string) => data.findings_by_source[k] ?? 0;

  return (
    <>
      <PageHeader title="Overview" subtitle="Each pull request's latest finished analysis, across your repositories." />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Repositories" value={data.repositories} to="/repositories" />
        <Stat label="Pull requests analyzed" value={data.pull_requests_analyzed} note={`of ${data.pull_requests} seen`} to="/pull-requests" />
        <Stat label="In progress" value={inProgress} note="pending or running" to="/analysis" />
        <Stat label="Failed analyses" value={data.run_statuses.failed ?? 0} to="/analysis?status=failed" />
      </div>

      <h2 className="mb-2 mt-8 text-sm font-semibold">Findings</h2>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Severity label="Critical · exposed secrets" value={critical} color="var(--sev-critical)" />
        <Severity label="High" value={Math.max(0, high)} color="var(--sev-high)" />
        <Severity label="Medium" value={data.findings.medium} color="var(--sev-medium)" />
        <Severity label="Low" value={data.findings.low} color="var(--sev-low)" />
      </div>
      <p className="mt-2 text-xs text-muted">
        Counts findings on lines each pull request changed. Critical means a secret found by Gitleaks.
      </p>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Findings by source" note="AI findings are suspicions, not confirmed." />
          <div className="p-4">
            <SplitBar empty="No findings."
              segments={[
                { label: "Semgrep", value: source("semgrep"), color: "var(--sev-low)" },
                { label: "Gitleaks", value: source("gitleaks"), color: "var(--sev-critical)" },
                { label: "AI suspicion", value: source("ai"), color: "var(--accent)" },
              ]} />
          </div>
        </Card>
        <Card>
          <CardHeader title="Pull request risk" note="Risk level of each PR's latest analysis." />
          <div className="p-4">
            <BarList empty="No finished analyses yet."
              rows={[
                { label: "Critical", value: risk("critical"), color: "var(--sev-critical)" },
                { label: "High", value: risk("high"), color: "var(--sev-high)" },
                { label: "Medium", value: risk("medium"), color: "var(--sev-medium)" },
                { label: "Low", value: risk("low"), color: "var(--sev-low)" },
                { label: "No risk", value: risk("none"), color: "var(--ok)" },
                { label: "Unknown", value: risk("unknown"), color: "var(--info)" },
              ]} />
          </div>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Findings over time" note="Findings on changed lines, by severity. Each pull request counts once per day, from its last finished analysis. Critical means a secret." />
        <div className="p-4"><FindingBars days={data.findings_per_day} /></div>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Analysis activity" note="Analyses started per day, last 30 days. Failed ones in red." />
        <div className="p-4"><DayBars days={data.runs_per_day} /></div>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Recent analyses" action={<Link to="/analysis" className="text-xs text-muted hover:text-fg">View all</Link>} />
        {data.recent_runs.length === 0 ? (
          <EmptyState title="No analyses yet">
            Open or update a pull request in a repository where PR Sentinel is installed. It will show up here.
          </EmptyState>
        ) : (
          <Table>
            <thead><tr><Th>Pull request</Th><Th>Status</Th><Th>Risk</Th><Th>Findings</Th><Th>Started</Th></tr></thead>
            <tbody>
              {data.recent_runs.map((r) => (
                <Tr key={r.id}>
                  <Td><PrLink runId={r.id} repo={r.repository} number={r.pull_request_number} title={r.pull_request_title} /></Td>
                  <Td><StatusTag status={r.status} /></Td>
                  <Td><RiskTag level={r.risk_level} /></Td>
                  <Td><FindingCounts run={r} /></Td>
                  <Td className="whitespace-nowrap text-muted">{timeAgo(r.created_at)}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </>
  );
}
