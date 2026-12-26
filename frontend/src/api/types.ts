import type { components } from "./schema";

type S = components["schemas"];
export type Overview = S["Overview"];
export type RepositoryItem = S["RepositoryItem"];
export type PullRequestItem = S["PullRequestItem"];
export type PullRequestPage = S["PullRequestPage"];
export type RunSummary = S["RunSummary"];
export type RunListItem = S["RunListItem"];
export type RunPage = S["RunPage"];
export type RunDetail = S["RunDetail"];
export type FindingOut = S["FindingOut"];
export type SettingsOut = S["SettingsOut"];
export type UserOut = S["UserOut"];

export type RunStatus = "queued" | "running" | "completed" | "partial" | "failed";
export type Severity = "critical" | "high" | "medium" | "low";

// RunDetail.ai is a free-form record on the server; these are the keys the worker writes.
export interface AiRecord {
  status: "ok" | "failed" | "skipped" | "disabled";
  model?: string;
  reason?: string;
  tokens_in?: number;
  tokens_out?: number;
  latency_ms?: number;
  cost_usd?: number | null;
  rejected?: number;
  omitted_files?: string[];
}
export type DayCount = S["DayCount"];
export type FindingDay = S["FindingDay"];
