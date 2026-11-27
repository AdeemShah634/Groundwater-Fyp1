import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The website asks its own address for /api/...; Vite passes those requests on to the API on port 8001.
// The browser then talks to one address only, and the API needs no cross-site settings.
const toApi = { "/api": "http://127.0.0.1:8001" };

export default defineConfig({
  plugins: [react()],
  server: { port: 5174, strictPort: true, proxy: toApi },
  preview: { port: 4174, strictPort: true, proxy: toApi },
});
