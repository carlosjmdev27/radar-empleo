import { Router } from "express";

import type { ReminderRepository } from "./repository.js";
import { applicationParams, putReminderBody, reminderTargetParams } from "./schemas.js";

/**
 * Rutas que solo usa offers-service (protegidas con la clave compartida en app.ts).
 * Todas son idempotentes: repetirlas deja el mismo resultado, así los reintentos son seguros.
 */
export function internalRoutes(repo: ReminderRepository): Router {
  const router = Router();

  router.put("/applications/:applicationId/reminders/:type", (req, res) => {
    const { applicationId, type } = reminderTargetParams.parse(req.params);
    const { title, due_at } = putReminderBody.parse(req.body);
    res.json({ success: true, data: repo.upsert({ applicationId, type, title, dueAt: due_at }) });
  });

  // Borra solo un tipo: al sincronizar se quitan los que ya no tocan sin tocar los demás.
  router.delete("/applications/:applicationId/reminders/:type", (req, res) => {
    const { applicationId, type } = reminderTargetParams.parse(req.params);
    res.json({ success: true, data: { deleted: repo.deleteOne(applicationId, type) } });
  });

  router.delete("/applications/:applicationId/reminders", (req, res) => {
    const { applicationId } = applicationParams.parse(req.params);
    res.json({ success: true, data: { deleted: repo.deleteByApplication(applicationId) } });
  });

  return router;
}
