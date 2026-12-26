export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

// Empty means same origin: /api and /auth are forwarded by Vite (dev) or nginx (container).
const BASE = ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "").replace(/\/$/, "");

export const apiUrl = (path: string) => BASE + path;

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), {
      credentials: "include",
      headers: { Accept: "application/json" },
      ...init,
    });
  } catch {
    throw new ApiError(0, "network", "Can't reach the PR Sentinel API. Check that it is running.");
  }
  if (response.status === 204) return undefined as T;
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    /* not JSON */
  }
  if (!response.ok) {
    const error = (body as { error?: { code?: string; message?: string } } | null)?.error;
    const invalid = response.status === 422;
    throw new ApiError(
      response.status,
      error?.code ?? (invalid ? "invalid_request" : "http_error"),
      error?.message ?? (invalid ? "The request was not valid." : `Request failed (${response.status}).`),
    );
  }
  return body as T;
}

const FRIENDLY: Record<string, string> = {
  network: "Can't reach the PR Sentinel API. Check that it is running.",
  not_authenticated: "Your session has ended. Sign in again.",
  not_found: "That item doesn't exist, or you don't have access to it.",
};

export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status >= 500) return "The server hit a problem. Try again in a moment.";
    return FRIENDLY[error.code] ?? error.message;
  }
  return "Something went wrong.";
}
