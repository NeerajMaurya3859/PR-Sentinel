import { Check, Minus } from "lucide-react";
import type { ReactNode } from "react";
import { useSettings } from "@/api/hooks";
import { ErrorState, LoadingRows, PageHeader } from "@/components/states";
import { Card, CardHeader } from "@/components/ui/card";
import { bytes } from "@/lib/format";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line px-4 py-2.5 text-sm last:border-b-0">
      <dt className="text-muted">{label}</dt><dd className="text-right">{children}</dd>
    </div>
  );
}

const Flag = ({ on, yes = "Configured", no = "Not configured" }: { on: boolean; yes?: string; no?: string }) => (
  <span className={on ? "inline-flex items-center gap-1.5 text-ok" : "inline-flex items-center gap-1.5 text-muted"}>
    {on ? <Check className="size-3.5" aria-hidden /> : <Minus className="size-3.5" aria-hidden />}{on ? yes : no}
  </span>
);

export default function Settings() {
  const { data: s, error, isLoading, refetch } = useSettings();
  return (
    <>
      <PageHeader title="Settings" subtitle="Read-only. These come from the server's environment; change them in .env and restart." />
      {error ? <Card><ErrorState error={error} retry={() => refetch()} /></Card>
        : isLoading || !s ? <Card><LoadingRows /></Card> : (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="GitHub" />
              <dl>
                <Row label="GitHub App ID"><Flag on={s.github_app_configured} /></Row>
                <Row label="Sign-in with GitHub"><Flag on={s.login_configured} /></Row>
                <Row label="Repositories you can access">{s.accessible_repositories}</Row>
                <Row label="Dashboard address"><code className="text-xs">{s.public_url}</code></Row>
                <Row label="Session length">{s.session_hours} hours</Row>
              </dl>
              <p className="px-4 pb-3 text-xs text-muted">The App ID is checked for presence only. Whether the private key and permissions work shows up when an analysis runs.</p>
            </Card>
            <Card>
              <CardHeader title="AI review" />
              <dl>
                <Row label="Status"><Flag on={s.ai_enabled} yes="Enabled" no="Off" /></Row>
                <Row label="Model">{s.ai_model ? <code className="text-xs">{s.ai_model}</code> : "—"}</Row>
                <Row label="Provider host">{s.ai_provider_host ? <code className="text-xs">{s.ai_provider_host}</code> : "—"}</Row>
              </dl>
              <p className="px-4 pb-3 text-xs text-muted">When enabled, changed code (with detected secrets removed) is sent to this provider. API keys are never shown here.</p>
            </Card>
            <Card>
              <CardHeader title="Scanners" />
              <dl>
                <Row label="Semgrep"><Flag on={s.scanners.semgrep} yes="Installed" no="Missing" /></Row>
                <Row label="Gitleaks"><Flag on={s.scanners.gitleaks} yes="Installed" no="Missing" /></Row>
                <Row label="Analysis version"><code className="text-xs">{s.analysis_version}</code></Row>
              </dl>
            </Card>
            <Card>
              <CardHeader title="Analysis limits" note="Larger pull requests are analyzed partially." />
              <dl>
                <Row label="Files per pull request">{s.limits.max_files}</Row>
                <Row label="Size per file">{bytes(s.limits.max_file_bytes)}</Row>
                <Row label="Total size">{bytes(s.limits.max_total_bytes)}</Row>
                <Row label="Code sent to the AI">{(s.limits.max_ai_prompt_chars / 1000).toFixed(0)}k characters</Row>
              </dl>
            </Card>
          </div>
        )}
    </>
  );
}
