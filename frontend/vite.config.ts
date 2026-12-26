import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

export default defineConfig(({ mode }) => {
  // DEV_API_TARGET is read here only, by the dev server. It never reaches the browser bundle.
  const target = loadEnv(mode, process.cwd(), "").DEV_API_TARGET || "http://localhost:8000";
  return {
    plugins: [react(), tailwindcss()],
    resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
    // Same-origin in development: the browser talks to Vite, which forwards to the API.
    // That keeps the session cookie first-party and needs no CORS.
    server: { proxy: { "/api": target, "/auth": target } },
    test: { environment: "jsdom", globals: true, setupFiles: ["./src/test/setup.ts"], css: false },
  };
});
