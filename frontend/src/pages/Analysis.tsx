import { useSearchParams } from "react-router-dom";
import { useRuns } from "@/api/hooks";
import type { RunStatus } from "@/api/types";
import { RiskTag, StatusTag } from "@/components/badges";
import { FindingCounts, PrLink } from "@/components/pr-ref";
import { EmptyState, ErrorState, LoadingRows, PageHeader, Pagination } from "@/components/states";
import { Card } from "@/components/ui/card";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { duration, shortSha, timeAgo } from "@/lib/format";
import { cn } from "@/lib/utils";

const LIMIT = 25;
const TABS: { value: RunStatus | ""; label: string }[] = [
  { value: "", label: "All" }, { value: "queued", label: "Pending" }, { value: "running", label: "Running" },
  { value: "completed", label: "Completed" }, { value: "partial", label: "Partial" }, { value: "failed", label: "Failed" },
];

export default function Analysis() {
  const [params, setParams] = useSearchParams();
  const status = (TABS.find((t) => t.value === params.get("status"))?.value || undefined) as RunStatus | undefined;
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const { data, error, isLoading, refetch } = useRuns({ status, offset, limit: LIMIT });

  const set = (next: Record<string, string>) => setParams({ ...(status ? { status } : {}), ...next });

  return (
    <>
      <PageHeader title="Analysis" subtitle="Every analysis run, newest first. Pending and running ones refresh automatically." />
      <div role="tablist" aria-label="Filter by status" className="mb-3 flex flex-wrap gap-1">
        {TABS.map((t) => (
          <button key={t.label} role="tab" aria-selected={(status ?? "") === t.value}
            onClick={() => setParams(t.value ? { status: t.value } : {})}
            className={cn("cursor-pointer rounded-md px-3 py-1 text-sm text-muted hover:bg-subtle hover:text-fg",
              (status ?? "") === t.value && "bg-subtle font-medium text-fg")}>
            {t.label}
          </button>
        ))}
      </div>
      <Card>
        {error ? <ErrorState error={error} retry={() => refetch()} />
          : isLoading || !data ? <LoadingRows />
          : data.items.length === 0 ? (
            <EmptyState title={status ? "No analyses with this status" : "No analyses yet"}>
              {status ? "Try another filter." : "They appear when a pull request is opened or updated."}
            </EmptyState>
          ) : (
            <>
              <Table>
                <thead><tr><Th>Pull request</Th><Th>Status</Th><Th>Risk</Th><Th>Findings</Th><Th>Commit</Th><Th>Started</Th><Th>Took</Th></tr></thead>
                <tbody>
                  {data.items.map((r) => (
                    <Tr key={r.id}>
                      <Td><PrLink runId={r.id} repo={r.repository} number={r.pull_request_number} title={r.pull_request_title} /></Td>
                      <Td><StatusTag status={r.status} /></Td>
                      <Td><RiskTag level={r.risk_level} /></Td>
                      <Td><FindingCounts run={r} /></Td>
                      <Td><code className="text-xs text-muted">{shortSha(r.head_sha)}</code></Td>
                      <Td className="whitespace-nowrap text-muted">{timeAgo(r.created_at)}</Td>
                      <Td className="whitespace-nowrap text-muted">{duration(r.created_at, r.finished_at)}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
              <Pagination total={data.total} offset={offset} limit={LIMIT} onChange={(o) => set({ offset: String(o) })} />
            </>
          )}
      </Card>
    </>
  );
}
