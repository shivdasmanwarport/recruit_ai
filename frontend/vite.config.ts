import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// FastAPI backend (uvicorn recruit_ai.app.main:app --reload)
const backend = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/search": backend,
      "/shortlist": backend,
      "/roles": backend,
      "/candidates": backend,
      "/health": backend,
    },
  },
});
