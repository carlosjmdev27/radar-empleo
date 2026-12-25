import { join } from "node:path";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Windows: si la carpeta actual llega con la unidad en minúscula ("d:\...", habitual en VS Code),
// Vitest arranca sus workers desde esa ruta pero Vite resuelve `import "vitest"` a "D:\...".
// Node las trata como dos módulos distintos y todos los tests fallan con "failed to find the
// current suite". El alias (solo en los tests) hace que usen la misma copia que el worker.
const vitestEntry = join(process.cwd(), "node_modules", "vitest", "dist", "index.js");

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
    alias: [{ find: /^vitest$/, replacement: vitestEntry }],
    setupFiles: ["./test/setup.ts"],
  },
});
