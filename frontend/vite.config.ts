/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev proxy: the browser calls the API paths on the Vite server, which forwards them to the backend.
const backend = "http://127.0.0.1:8000";
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(["/health", "/applications", "/decisions", "/audit", "/feedback"].map((p) => [p, backend])),
  },
  test: { environment: "jsdom", setupFiles: ["./src/setupTests.ts"] },
});
