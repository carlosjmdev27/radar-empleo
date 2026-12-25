import { z } from "zod";

import { TITLE_MAX } from "../limits.js";

/** UUID en minúsculas: SQLite distingue mayúsculas y un mismo id no debe contar como dos. */
const uuid = z
  .uuid({ error: "Debe ser un UUID" })
  .transform((value) => value.toLowerCase());

export const reminderIdParams = z.object({ id: uuid });

export const patchReminderBody = z.strictObject({
  done: z.boolean({ error: "Debe ser true o false" }),
});

export const reminderTargetParams = z.object({
  applicationId: uuid,
  type: z.enum(["follow_up", "interview"], { error: "Debe ser follow_up o interview" }),
});

export const applicationParams = z.object({ applicationId: uuid });

export const putReminderBody = z.strictObject({
  title: z
    .string({ error: "Debe ser un texto" })
    .trim()
    .min(1, { error: "No puede estar vacío" })
    .max(TITLE_MAX, { error: `Máximo ${String(TITLE_MAX)} caracteres` }),
  due_at: z.iso
    .datetime({ offset: true, error: "Debe ser una fecha ISO 8601 con zona horaria" })
    // Se guarda en UTC: pasado el año 9999, toISOString() da "+010000-..." y rompe el orden por texto.
    .refine((value) => new Date(value).getUTCFullYear() <= 9999, { error: "La fecha está fuera de rango" }),
});
