// Settings for building and serving the website.

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const toApi = { "/api": "http://127.0.0.1:8001" };

export default defineConfig({
  plugins: [react()],
  server: { port: 5174, strictPort: true, proxy: toApi },
  preview: { port: 4174, strictPort: true, proxy: toApi },
});
