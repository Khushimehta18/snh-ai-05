/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev proxy: the browser calls /health on the Vite server, which forwards to the backend.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/health": "http://127.0.0.1:8000" } },
  test: { environment: "jsdom", setupFiles: ["./src/setupTests.ts"] },
});
