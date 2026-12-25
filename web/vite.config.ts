import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    // Vite permite por defecto peticiones de otros puertos locales: se apaga (regla 5.C.2).
    cors: false,
    // Mismo origen. El más concreto primero; /internal nunca se reenvía.
    proxy: {
      "/api/reminders": "http://127.0.0.1:8001",
      "/api": "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom",
    // La caché de módulos en disco de Vitest 5 se queda obsoleta en Windows y hace fallar
    // todos los archivos con "failed to find the current suite". Sin ella va igual de bien.
    fsModuleCache: false,
    setupFiles: ["./test/setup.ts"],
  },
});
