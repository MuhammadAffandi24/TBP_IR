import { existsSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const MUSIC = fileURLToPath(new URL("./public/music/", import.meta.url));

/** Tulis daftar isi public/music/ ke list.json, karena browser tidak bisa membaca isi folder. */
function musicList() {
  const write = () => {
    if (!existsSync(MUSIC)) return;
    const songs = readdirSync(MUSIC).filter((f) => /\.(mp3|m4a|ogg)$/i.test(f)).sort((a, b) => a.localeCompare(b));
    writeFileSync(`${MUSIC}list.json`, JSON.stringify(songs));
  };
  return {
    name: "music-list",
    buildStart: write,
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url.includes("/music/list.json")) write(); // lagu baru terbaca cukup dengan muat ulang halaman
        next();
      });
    },
  };
}

// base relatif: halaman juga berjalan di bawah sub-path, misalnya /proxy/8000/ di code-server.
export default defineConfig({
  base: "./",
  plugins: [react(), musicList()],
  build: { outDir: "../serving/static", emptyOutDir: true },
  server: { proxy: Object.fromEntries(["/health", "/check"].map((p) => [p, "http://127.0.0.1:8000"])) },
});
