import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "@/App";
import Overview from "@/pages/Overview";
import RunDetail from "@/pages/RunDetail";
import { mockApi, renderAt } from "./helpers";

const counts = (high = 0, medium = 0, low = 0) => ({ high, medium, low });

const finding = (o: object) => ({
  id: 1, source: "semgrep", rule_id: "py-unsafe-yaml", severity: "high", file_path: "app/a b.py", line: 4,
  end_line: 4, message: "yaml.load without a safe loader", counted: true, confidence: null, evidence: null,
  impact: null, suggestion: null,
  github_url: "https://github.com/me/demo/blob/" + "b".repeat(40) + "/app/a%20b.py#L4", ...o });

const run = (o: object = {}) => ({
  id: 5, status: "completed", risk_level: "critical", publish_status: "published", head_sha: "b".repeat(40),
  created_at: "2026-12-21T10:00:00Z", finished_at: "2026-12-21T10:01:00Z", findings: counts(2, 0, 1),
  base_sha: "a".repeat(40), analysis_version: "1", started_at: "2026-12-21T10:00:05Z", error: null,
  publish_error: null, repository_id: 1, repository: "me/demo", private: true, pull_request_id: 3,
  pull_request_number: 7, pull_request_title: "Add login", pull_request_state: "open",
  pull_request_url: "https://github.com/me/demo/pull/7",
  scanners: [{ scanner: "gitleaks", status: "ok", finding_count: 1, error: null },
             { scanner: "semgrep", status: "timeout", finding_count: 0, error: "scanner took too long" }],
  ai: { status: "ok", model: "gemini-x", tokens_in: 900, tokens_out: 100, latency_ms: 2500, rejected: 1 },
  files_scanned: 2, skipped_files: [{ path: "logo.png", reason: "binary" }], changed_symbols: {},
  all_findings: [
    finding({ id: 1, source: "gitleaks", rule_id: "github-pat", message: "GitHub token", line: 2 }),
    finding({ id: 2 }),
    finding({ id: 3, source: "ai", rule_id: "ai-logic", severity: "low", confidence: "medium",
      message: "Overdraft allowed", evidence: "balance - amount", impact: "Negative balance", suggestion: "Check the amount" }),
    finding({ id: 4, rule_id: "py-weak-hash", severity: "medium", counted: false, message: "md5 is weak" }),
  ], ...o });

const detailRoutes = (r = run()) => ({
  "/api/v1/runs/5": { body: r },
  "/api/v1/runs": { body: { total: 1, items: [] } },
});

const renderRun = () => renderAt(<Routes><Route path="/runs/:id" element={<RunDetail />} /></Routes>, "/runs/5");

describe("run detail", () => {
  it("groups findings by severity, treats secrets as critical and separates AI suspicions", async () => {
    mockApi(detailRoutes());
    renderRun();
    expect(await screen.findByText("Add login")).toBeInTheDocument();
    const critical = screen.getByRole("region", { name: "critical findings" });
    expect(within(critical).getByText("GitHub token")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "high findings" })).getByText(/yaml.load/)).toBeInTheDocument();
    const low = within(screen.getByRole("region", { name: "low findings" }));
    expect(low.getByText(/AI suspicion · medium confidence/)).toBeInTheDocument();
    expect(low.getByText("balance - amount")).toBeInTheDocument();
    expect(low.getByText("Check the amount")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /Open on GitHub|app\/a b.py:4/ })[0]).toHaveAttribute("href", expect.stringContaining("/blob/"));
  });

  it("hides findings on unchanged lines until asked", async () => {
    mockApi(detailRoutes());
    renderRun();
    await screen.findByText("Add login");
    expect(screen.queryByText("md5 is weak")).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText(/Include 1 on unchanged lines/));
    expect(screen.getByText("md5 is weak")).toBeInTheDocument();
    expect(screen.getByText(/on a line this PR didn't change/)).toBeInTheDocument();
  });

  it("filters by source", async () => {
    mockApi(detailRoutes());
    renderRun();
    await screen.findByText("Add login");
    await userEvent.click(screen.getByRole("tab", { name: /Gitleaks/ }));
    expect(screen.getByText("GitHub token")).toBeInTheDocument();
    expect(screen.queryByText(/yaml.load/)).not.toBeInTheDocument();
  });

  it("shows scanner failures, AI details and skipped files honestly", async () => {
    mockApi(detailRoutes());
    renderRun();
    await screen.findByText("Add login");
    expect(screen.getByText("timeout")).toBeInTheDocument();
    expect(screen.getByText(/gemini-x · 1000 tokens/)).toBeInTheDocument();
    expect(screen.getByText(/1 unsupported claim/)).toBeInTheDocument();
    expect(screen.getByText(/1 skipped/)).toBeInTheDocument();
  });

  it("explains pending and failed runs", async () => {
    mockApi(detailRoutes(run({ status: "queued", all_findings: [], risk_level: null })));
    renderRun();
    expect(await screen.findByText(/Waiting for a worker/)).toBeInTheDocument();
    expect(screen.getByText("The analysis hasn't finished yet.")).toBeInTheDocument();
  });

  it("shows a friendly message for a run you cannot see", async () => {
    mockApi({ "/api/v1/runs/5": { status: 404, body: { error: { code: "not_found", message: "Run not found" } } } });
    renderRun();
    expect(await screen.findByText(/doesn't exist, or you don't have access/)).toBeInTheDocument();
  });
});

const overview = (o: object = {}) => ({
  repositories: 2, pull_requests: 5, pull_requests_analyzed: 4, findings: counts(5, 3, 2), exposed_secrets: 2,
  findings_by_source: { semgrep: 6, gitleaks: 2, ai: 2 }, pr_risk_levels: { critical: 1, none: 3 },
  run_statuses: { completed: 4, failed: 1, queued: 1 }, runs_per_day: Array.from({ length: 30 }, (_, i) => ({
    date: `2026-11-${String(i + 1).padStart(2, "0")}`, total: i === 29 ? 3 : 0, failed: i === 29 ? 1 : 0 })),
  findings_per_day: Array.from({ length: 30 }, (_, i) => ({
    date: `2026-11-${String(i + 1).padStart(2, "0")}`, critical: i === 29 ? 2 : 0, high: i === 29 ? 3 : 0, medium: 0, low: 0 })),
  recent_runs: [], ...o });

describe("overview", () => {
  it("separates critical secrets from high findings", async () => {
    mockApi({ "/api/v1/overview": { body: overview() } });
    renderAt(<Overview />);
    const critical = (await screen.findByText(/Critical · exposed secrets/)).parentElement!;
    expect(within(critical).getByText("2")).toBeInTheDocument();
    expect(within(screen.getByRole("group", { name: "High findings" })).getByText("3")).toBeInTheDocument(); // 5 high - 2 secrets
    expect(screen.getByText("of 5 seen")).toBeInTheDocument();
    expect(screen.getByText("No analyses yet")).toBeInTheDocument();
  });

  it("draws the findings trend, or says there are none", async () => {
    mockApi({ "/api/v1/overview": { body: overview() } });
    renderAt(<Overview />);
    expect(await screen.findByRole("img", { name: "5 findings in the last 30 days" })).toBeInTheDocument();
  });

  it("explains an empty findings trend", async () => {
    const none = Array.from({ length: 30 }, (_, i) => ({ date: `2026-11-${String(i + 1).padStart(2, "0")}`, critical: 0, high: 0, medium: 0, low: 0 }));
    mockApi({ "/api/v1/overview": { body: overview({ findings_per_day: none }) } });
    renderAt(<Overview />);
    expect(await screen.findByText("No findings in the last 30 days.")).toBeInTheDocument();
  });

  it("shows an error with a retry", async () => {
    mockApi({ "/api/v1/overview": { status: 500, body: { error: { code: "x", message: "boom" } } } });
    renderAt(<Overview />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/server hit a problem/);
    expect(screen.getByRole("button", { name: /Try again/ })).toBeInTheDocument();
  });
});

describe("authentication", () => {
  it("sends a signed-out visitor to the login page", async () => {
    mockApi({ "/auth/me": { status: 401, body: { error: { code: "not_authenticated", message: "Sign in" } } } });
    renderAt(<App />, "/analysis");
    expect(await screen.findByRole("link", { name: /Continue with GitHub/ })).toHaveAttribute("href", "/auth/github/login");
  });

  it("shows why sign-in failed", async () => {
    mockApi({ "/auth/me": { status: 401, body: { error: { code: "not_authenticated", message: "x" } } } });
    renderAt(<App />, "/login?error=denied");
    expect(await screen.findByRole("alert")).toHaveTextContent(/cancelled/);
  });

  it("shows the app for a signed-in user", async () => {
    mockApi({ "/auth/me": { body: { login: "octo", avatar_url: null, repository_count: 1 } },
      "/api/v1/overview": { body: overview() } });
    renderAt(<App />, "/");
    await waitFor(() => expect(screen.getByText("octo")).toBeInTheDocument());
    expect(await screen.findByText("Findings")).toBeInTheDocument();
  });
});
