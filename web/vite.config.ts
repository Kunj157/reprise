import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const server = process.env.REPRISE_SERVER ?? "http://127.0.0.1:8451";

export default defineConfig({
  // The server gives the app out below /app, and the public page below another path.
  base: "./",
  plugins: [react()],
  // The viewer finds its WebAssembly file next to its own script.
  optimizeDeps: { exclude: ["@rerun-io/web-viewer"] },
  build: { target: "es2022", chunkSizeWarningLimit: 1000 },
  server: { proxy: { "/groups": server, "/recordings": server } },
});
