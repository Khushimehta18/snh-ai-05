/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Dev proxy: the browser calls the API paths on the Vite server, which forwards them to the backend.
// If the backend has API_TOKEN set, put the same value in frontend/.env.local as API_TOKEN (no VITE_ prefix): the proxy
// adds the Authorization header on the server side, so the token is never sent to or stored in the browser.
const backend = "http://127.0.0.1:8000";

export default defineConfig(({ mode }) => {
  const token = loadEnv(mode, ".", "").API_TOKEN;
  const headers = token ? { Authorization: `Bearer ${token}` } : undefined;
  const target = { target: backend, headers };
  return {
    plugins: [react()],
    server: {
      proxy: Object.fromEntries(["/health", "/applications", "/decisions", "/audit", "/feedback"].map((p) => [p, target])),
    },
    test: { environment: "jsdom", setupFiles: ["./src/setupTests.ts"] },
  };
});
