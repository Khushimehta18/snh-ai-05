/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type Plugin } from "vite";
import { contentSecurityPolicy } from "./src/csp";

// Dev proxy: the browser calls the API paths on the Vite server, which forwards them to the backend.
// If the backend has API_TOKEN set, put the same value in frontend/.env.local as API_TOKEN (no VITE_ prefix): the proxy
// adds the Authorization header on the server side, so the token is never sent to or stored in the browser.
const backend = "http://127.0.0.1:8000";

/** Adds the content security policy to the built index.html only (the dev server needs inline scripts). */
function csp(apiBase: string): Plugin {
  return {
    name: "trustchain-csp",
    apply: "build",
    transformIndexHtml: () => [
      { tag: "meta", attrs: { "http-equiv": "Content-Security-Policy", content: contentSecurityPolicy(apiBase) }, injectTo: "head-prepend" },
    ],
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  const headers = env.API_TOKEN ? { Authorization: `Bearer ${env.API_TOKEN}` } : undefined;
  const target = { target: backend, headers };
  return {
    plugins: [react(), csp(env.VITE_API_BASE ?? "")],
    server: {
      proxy: Object.fromEntries(["/health", "/applications", "/decisions", "/audit", "/feedback"].map((p) => [p, target])),
    },
    test: { environment: "jsdom", setupFiles: ["./src/setupTests.ts"] },
  };
});
