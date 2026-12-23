import { z } from "zod";

import { INTERNAL_KEY_MIN } from "./limits.js";

const PORT_ERROR = "REMINDERS_PORT debe ser un número entero entre 1 y 65535";
const EXAMPLE_KEY = "cambia-esta-clave-por-una-larga-y-aleatoria";

export interface Config {
  port: number;
  dbPath: string;
  internalApiKey: string;
}

export class ConfigError extends Error {}

const schema = z.object({
  REMINDERS_PORT: z.coerce
    .number({ error: PORT_ERROR })
    .int({ error: PORT_ERROR })
    .min(1, { error: PORT_ERROR })
    .max(65535, { error: PORT_ERROR })
    .default(8001),
  REMINDERS_DB_PATH: z
    .string()
    .trim()
    .min(1, { error: "REMINDERS_DB_PATH no puede estar vacía" })
    .default("data/reminders.sqlite"),
  // Misma regla que offers-service: se recortan los espacios y solo ASCII imprimible,
  // para que una clave mal copiada no parezca una caída del servicio.
  INTERNAL_API_KEY: z
    .string({ error: "INTERNAL_API_KEY es obligatoria" })
    .trim()
    .regex(/^[\x20-\x7E]*$/, { error: "INTERNAL_API_KEY solo puede tener caracteres ASCII imprimibles" })
    .min(INTERNAL_KEY_MIN, { error: `INTERNAL_API_KEY debe tener al menos ${String(INTERNAL_KEY_MIN)} caracteres` })
    .refine((key) => key !== EXAMPLE_KEY, { error: "INTERNAL_API_KEY tiene el valor de ejemplo" }),
});

/** Lee y valida las variables de entorno. Los mensajes nunca incluyen el valor de la clave. */
export function loadConfig(env: NodeJS.ProcessEnv): Config {
  const result = schema.safeParse(env);
  if (!result.success) {
    const messages = result.error.issues.map((issue) => issue.message);
    throw new ConfigError(`Configuración no válida: ${messages.join("; ")}`);
  }
  const { REMINDERS_PORT, REMINDERS_DB_PATH, INTERNAL_API_KEY } = result.data;
  return { port: REMINDERS_PORT, dbPath: REMINDERS_DB_PATH, internalApiKey: INTERNAL_API_KEY };
}
