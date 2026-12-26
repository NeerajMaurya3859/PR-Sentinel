import { Navigate, useSearchParams } from "react-router-dom";
import { apiUrl } from "@/api/client";
import { useMe } from "@/api/hooks";
import { Logo } from "@/components/layout";
import { Button } from "@/components/ui/button";

const GitHubMark = () => (
  <svg viewBox="0 0 16 16" className="size-4" fill="currentColor" aria-hidden>
    <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z" />
  </svg>
);

const MESSAGES: Record<string, string> = {
  denied: "GitHub sign-in was cancelled.",
  state: "The sign-in session expired or didn't match. Try again.",
  github: "GitHub didn't complete the sign-in. Try again.",
  not_configured: "Sign-in isn't set up on the server. An administrator needs to add GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET.",
};

export default function Login() {
  const [params] = useSearchParams();
  const me = useMe();
  if (me.data) return <Navigate to="/" replace />;
  const error = params.get("error");
  return (
    <div className="grid min-h-screen place-items-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex justify-center"><Logo /></div>
        <div className="rounded-lg border border-line bg-panel p-6">
          <h1 className="text-lg font-semibold tracking-tight">Sign in</h1>
          <p className="mt-1 text-sm text-muted">
            You'll see the repositories where PR Sentinel is installed and that your GitHub account can access.
          </p>
          {error && (
            <p role="alert" className="mt-4 rounded-md border border-line bg-subtle px-3 py-2 text-sm">
              {MESSAGES[error] ?? "Sign-in failed."}
            </p>
          )}
          <Button asChild variant="primary" className="mt-5 w-full">
            <a href={apiUrl("/auth/github/login")}><GitHubMark /> Continue with GitHub</a>
          </Button>
        </div>
      </div>
    </div>
  );
}
