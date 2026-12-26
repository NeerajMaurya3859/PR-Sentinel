import { ExternalLink, Lock } from "lucide-react";
import { Link } from "react-router-dom";
import { useRepositories, useSettings } from "@/api/hooks";
import { EmptyState, ErrorState, LoadingRows, PageHeader } from "@/components/states";
import { Card } from "@/components/ui/card";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { timeAgo } from "@/lib/format";

export default function Repositories() {
  const { data, error, isLoading, refetch } = useRepositories();
  const settings = useSettings();
  return (
    <>
      <PageHeader title="Repositories"
        subtitle={settings.data
          ? `${settings.data.accessible_repositories} repositories where the app is installed and your account has access. Only those that have sent a pull request event are listed below.`
          : "Repositories where the app is installed and your account has access."} />
      <Card>
        {error ? <ErrorState error={error} retry={() => refetch()} />
          : isLoading || !data ? <LoadingRows />
          : data.length === 0 ? (
            <EmptyState title="No repositories yet">
              A repository appears here after its first pull request event reaches PR Sentinel. Install the GitHub App on a
              repository and open a pull request.
            </EmptyState>
          ) : (
            <Table>
              <thead><tr><Th>Repository</Th><Th>Pull requests</Th><Th>Analyses</Th><Th>Last analysis</Th><Th><span className="sr-only">GitHub</span></Th></tr></thead>
              <tbody>
                {data.map((r) => (
                  <Tr key={r.id}>
                    <Td>
                      <Link to={`/pull-requests?repository=${r.id}`} className="font-medium hover:underline">{r.full_name}</Link>
                      {r.private && <Lock className="ml-1.5 inline size-3 text-muted" aria-label="Private repository" />}
                    </Td>
                    <Td className="tabular-nums">{r.pull_request_count}</Td>
                    <Td className="tabular-nums">{r.run_count}</Td>
                    <Td className="text-muted">{timeAgo(r.last_analysis_at)}</Td>
                    <Td>
                      <a href={r.url} target="_blank" rel="noreferrer noopener" aria-label={`Open ${r.full_name} on GitHub`}
                        className="text-muted hover:text-fg"><ExternalLink className="size-4" /></a>
                    </Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
          )}
      </Card>
    </>
  );
}
