import { defineConfig } from "vitest/config";

// fsModuleCache: la caché de módulos en disco de Vitest 5 se queda obsoleta en Windows y hace
// fallar todos los archivos con "failed to find the current suite".
export default defineConfig({ test: { include: ["test/**/*.test.ts"], fsModuleCache: false } });
