import js from "@eslint/js";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist/", "eslint.config.js"] },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  {
    languageOptions: { parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname } },
    rules: {
      "no-console": "error",
      // Un parámetro con "_" delante es intencionadamente no usado (p. ej. next en el manejador de errores).
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
  {
    // Únicos puntos con salida por consola: arranque y errores no controlados.
    files: ["src/server.ts", "src/errors.ts"],
    rules: { "no-console": "off" },
  },
);
