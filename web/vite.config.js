import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// base relatif: halaman juga berjalan di bawah sub-path, misalnya /proxy/8000/ di code-server.
export default defineConfig({
  base: "./",
  plugins: [react()],
  build: { outDir: "../serving/static", emptyOutDir: true },
  server: { proxy: Object.fromEntries(["/health", "/check"].map((p) => [p, "http://127.0.0.1:8000"])) },
});
