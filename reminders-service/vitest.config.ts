import { join } from "node:path";

import { defineConfig } from "vitest/config";

// Windows: si la carpeta actual llega con la unidad en minúscula ("d:\...", habitual en VS Code),
// Vitest arranca sus workers desde esa ruta pero Vite resuelve `import "vitest"` a "D:\...".
// Node las trata como dos módulos distintos y todos los archivos fallan con "failed to find the
// current suite". El alias hace que los tests usen la misma copia que el worker.
const vitestEntry = join(process.cwd(), "node_modules", "vitest", "dist", "index.js");

export default defineConfig({
  test: { include: ["test/**/*.test.ts"], alias: [{ find: /^vitest$/, replacement: vitestEntry }] },
});
