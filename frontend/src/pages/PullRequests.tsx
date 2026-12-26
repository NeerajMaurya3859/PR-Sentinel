import { ExternalLink } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { usePullRequests, useRepositories } from "@/api/hooks";
import { RiskTag, StatusTag } from "@/components/badges";
import { FindingCounts } from "@/components/pr-ref";
import { EmptyState, ErrorState, LoadingRows, PageHeader, Pagination } from "@/components/states";
import { Card } from "@/components/ui/card";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { timeAgo } from "@/lib/format";

const LIMIT = 25;

export default function PullRequests() {
  const [params, setParams] = useSearchParams();
  const repositoryId = Number(params.get("repository")) || undefined;
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const repos = useRepositories();
  const { data, error, isLoading, refetch } = usePullRequests({ repositoryId, offset, limit: LIMIT });

  return (
    <>
      <PageHeader title="Pull requests" subtitle="With the status and risk of their latest analysis."
        actions={
          <select aria-label="Repository" value={repositoryId ?? ""}
            onChange={(e) => setParams(e.target.value ? { repository: e.target.value } : {})}
            className="h-9 rounded-md border border-line bg-panel px-2 text-sm">
            <option value="">All repositories</option>
            {repos.data?.map((r) => <option key={r.id} value={r.id}>{r.full_name}</option>)}
          </select>
        } />
      <Card>
        {error ? <ErrorState error={error} retry={() => refetch()} />
          : isLoading || !data ? <LoadingRows />
          : data.items.length === 0 ? (
            <EmptyState title="No pull requests yet">
              Pull requests appear after GitHub sends an event for one in a repository where the app is installed.
            </EmptyState>
          ) : (
            <>
              <Table>
                <thead><tr><Th>Pull request</Th><Th>State</Th><Th>Analysis</Th><Th>Risk</Th><Th>Findings</Th><Th>Last run</Th><Th><span className="sr-only">GitHub</span></Th></tr></thead>
                <tbody>
                  {data.items.map((pr) => (
                    <Tr key={pr.id}>
                      <Td>
                        <div className="min-w-0 max-w-[26rem]">
                          {pr.latest_run
                            ? <Link to={`/runs/${pr.latest_run.id}`} className="block truncate font-medium hover:underline">{pr.title}</Link>
                            : <span className="block truncate font-medium">{pr.title}</span>}
                          <div className="truncate text-xs text-muted">{pr.repository} #{pr.number}</div>
                        </div>
                      </Td>
                      <Td className="text-muted capitalize">{pr.state}</Td>
                      <Td>{pr.latest_run ? <StatusTag status={pr.latest_run.status} /> : <span className="text-muted">—</span>}</Td>
                      <Td><RiskTag level={pr.latest_run?.risk_level} /></Td>
                      <Td>{pr.latest_run ? <FindingCounts run={pr.latest_run} /> : "—"}</Td>
                      <Td className="whitespace-nowrap text-muted">{timeAgo(pr.latest_run?.created_at)}</Td>
                      <Td>
                        <a href={pr.url} target="_blank" rel="noreferrer noopener" aria-label={`Open ${pr.repository} #${pr.number} on GitHub`}
                          className="text-muted hover:text-fg"><ExternalLink className="size-4" /></a>
                      </Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
              <Pagination total={data.total} offset={offset} limit={LIMIT}
                onChange={(o) => setParams({ ...(repositoryId ? { repository: String(repositoryId) } : {}), offset: String(o) })} />
            </>
          )}
      </Card>
    </>
  );
}
