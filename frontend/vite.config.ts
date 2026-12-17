import { fileURLToPath, URL } from "node:url"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: "serve",
  },
  plugins: [react(), tailwindcss()],
  resolve: {
    // Lets imports use "@/..." for anything under src/ (shadcn/ui relies on this)
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    // In development the page (port 5173) and the API (port 8000) come from two servers.
    // The dev server forwards every /api request to FastAPI, so the browser sees one origin:
    // no CORS setup, and the session cookie (Phase 4) is sent without extra work.
    // In production a reverse proxy does the same job (Phase 9).
    // 127.0.0.1 rather than localhost: Node can resolve localhost to the IPv6 address ::1,
    // and Uvicorn listens only on IPv4 by default.
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
})
