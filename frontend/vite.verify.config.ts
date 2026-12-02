import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Temporary verification config: proxies to a second backend on port 8001.
const backend = "http://127.0.0.1:8001";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true,
    proxy: {
      "/search": backend,
      "/shortlist": backend,
      "/roles": backend,
      "/candidates": backend,
      "/health": backend,
    },
  },
});
