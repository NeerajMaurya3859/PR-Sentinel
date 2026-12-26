import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api, ApiError } from "./client";
import type {
  Overview, PullRequestPage, RepositoryItem, RunDetail, RunPage, RunStatus, SettingsOut, UserOut,
} from "./types";

const ACTIVE = ["queued", "running"];
const POLL_MS = 4000;

const qs = (params: Record<string, string | number | undefined>) => {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && p.set(k, String(v)));
  const s = p.toString();
  return s ? `?${s}` : "";
};

/** Poll only while something is waiting or running, so an idle dashboard makes no requests. */
const pollWhile = (active: (data: any) => boolean) => ({
  refetchInterval: (query: { state: { data: unknown } }) =>
    query.state.data && active(query.state.data) ? POLL_MS : (false as const),
});

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => api<UserOut>("/auth/me"), staleTime: 60_000, retry: false });

export const useOverview = () =>
  useQuery({
    queryKey: ["overview"],
    queryFn: () => api<Overview>("/api/v1/overview"),
    ...pollWhile((d: Overview) => (d.run_statuses.queued ?? 0) + (d.run_statuses.running ?? 0) > 0),
  });

export const useRepositories = () =>
  useQuery({ queryKey: ["repositories"], queryFn: () => api<RepositoryItem[]>("/api/v1/repositories") });

export const usePullRequests = (p: { repositoryId?: number; offset: number; limit: number }) =>
  useQuery({
    queryKey: ["pull-requests", p],
    queryFn: () =>
      api<PullRequestPage>(
        `/api/v1/pull-requests${qs({ repository_id: p.repositoryId, offset: p.offset, limit: p.limit })}`),
    placeholderData: keepPreviousData,
    ...pollWhile((d: PullRequestPage) =>
      d.items.some((i) => i.latest_run && ACTIVE.includes(i.latest_run.status))),
  });

export const useRuns = (p: { status?: RunStatus; pullRequestId?: number; offset: number; limit: number }) =>
  useQuery({
    queryKey: ["runs", p],
    queryFn: () =>
      api<RunPage>(`/api/v1/runs${qs({
        status: p.status, pull_request_id: p.pullRequestId, offset: p.offset, limit: p.limit })}`),
    placeholderData: keepPreviousData,
    ...pollWhile((d: RunPage) => d.items.some((i) => ACTIVE.includes(i.status))),
  });

export const useRun = (id: number) =>
  useQuery({
    queryKey: ["run", id],
    queryFn: () => api<RunDetail>(`/api/v1/runs/${id}`),
    retry: (count, error) => !(error instanceof ApiError && [401, 404].includes(error.status)) && count < 2,
    ...pollWhile((d: RunDetail) => ACTIVE.includes(d.status) || d.publish_status === "pending"),
  });

export const useSettings = () =>
  useQuery({ queryKey: ["settings"], queryFn: () => api<SettingsOut>("/api/v1/settings") });
