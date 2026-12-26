import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { ThemeProvider } from "@/lib/theme";

type Routes = Record<string, { status?: number; body?: unknown } | (() => Promise<never>)>;

/** Stub fetch with canned JSON by path (query string ignored). Anything else is a test error. */
export function mockApi(routes: Routes) {
  const calls: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const path = String(url).split("?")[0];
    calls.push(String(url));
    const route = routes[path];
    if (!route) throw new Error(`unexpected request: ${url}`);
    if (typeof route === "function") return route();
    return new Response(route.status === 204 ? null : JSON.stringify(route.body ?? {}), {
      status: route.status ?? 200, headers: { "Content-Type": "application/json" } });
  }));
  return calls;
}

export function renderAt(ui: ReactElement, path = "/") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider><MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter></ThemeProvider>
    </QueryClientProvider>,
  );
}
